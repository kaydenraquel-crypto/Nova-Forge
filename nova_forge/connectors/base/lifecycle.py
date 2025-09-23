"""
Connector Lifecycle Management for Nova Forge

Manages the complete lifecycle of connectors including initialization,
state transitions, resource management, and graceful shutdown.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from enum import Enum, auto
from contextlib import asynccontextmanager
import signal
import sys

from .connector import BaseConnector, ConnectorState, HealthStatus
from .registry import ConnectorRegistry, registry

logger = logging.getLogger(__name__)


class LifecycleEvent(Enum):
    """Lifecycle events"""
    INITIALIZING = auto()
    INITIALIZED = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    DISCONNECTING = auto()
    DISCONNECTED = auto()
    RECONNECTING = auto()
    HEALTHCHECK = auto()
    ERROR = auto()
    SHUTDOWN = auto()


@dataclass
class LifecycleTransition:
    """Represents a lifecycle state transition"""
    from_state: ConnectorState
    to_state: ConnectorState
    event: LifecycleEvent
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LifecyclePolicy:
    """Policy for lifecycle management"""
    auto_connect: bool = True
    auto_reconnect: bool = True
    max_reconnect_attempts: int = 3
    reconnect_delay: float = 5.0
    health_check_interval: float = 30.0
    max_initialization_time: float = 60.0
    max_shutdown_time: float = 30.0
    resource_cleanup: bool = True
    persist_state: bool = False


class LifecycleManager:
    """
    Manages the lifecycle of all connectors.

    Features:
    - Orchestrated startup and shutdown
    - State transition management
    - Resource lifecycle management
    - Graceful error handling
    - Event-driven lifecycle hooks
    """

    def __init__(self, registry: Optional[ConnectorRegistry] = None):
        """Initialize the lifecycle manager"""
        self.registry = registry or ConnectorRegistry()
        self.policies: Dict[str, LifecyclePolicy] = {}
        self.transitions: Dict[str, List[LifecycleTransition]] = {}
        self.event_handlers: Dict[LifecycleEvent, List[Callable]] = {}
        self._running = False
        self._tasks: Set[asyncio.Task] = set()
        self._shutdown_event = asyncio.Event()

        # Register signal handlers
        self._register_signal_handlers()

        logger.info("LifecycleManager initialized")

    def _register_signal_handlers(self) -> None:
        """Register signal handlers for graceful shutdown"""
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, self._handle_shutdown_signal)

    def _handle_shutdown_signal(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, initiating shutdown")
        self._shutdown_event.set()

    # Policy management

    def set_policy(self, connector_name: str, policy: LifecyclePolicy) -> None:
        """
        Set lifecycle policy for a connector.

        Args:
            connector_name: Name of the connector
            policy: Lifecycle policy
        """
        self.policies[connector_name] = policy
        logger.info(f"Set lifecycle policy for {connector_name}")

    def get_policy(self, connector_name: str) -> LifecyclePolicy:
        """
        Get lifecycle policy for a connector.

        Args:
            connector_name: Name of the connector

        Returns:
            Lifecycle policy (default if not set)
        """
        return self.policies.get(connector_name, LifecyclePolicy())

    # Event handling

    def on(self, event: LifecycleEvent, handler: Callable) -> None:
        """
        Register an event handler.

        Args:
            event: Lifecycle event
            handler: Event handler function
        """
        if event not in self.event_handlers:
            self.event_handlers[event] = []
        self.event_handlers[event].append(handler)

    async def _emit_event(
        self,
        event: LifecycleEvent,
        connector_name: str,
        **metadata
    ) -> None:
        """
        Emit a lifecycle event.

        Args:
            event: Lifecycle event
            connector_name: Name of the connector
            **metadata: Event metadata
        """
        # Record transition if state changed
        if "from_state" in metadata and "to_state" in metadata:
            transition = LifecycleTransition(
                from_state=metadata["from_state"],
                to_state=metadata["to_state"],
                event=event,
                metadata=metadata
            )

            if connector_name not in self.transitions:
                self.transitions[connector_name] = []
            self.transitions[connector_name].append(transition)

        # Call event handlers
        if event in self.event_handlers:
            for handler in self.event_handlers[event]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(connector_name, **metadata)
                    else:
                        handler(connector_name, **metadata)
                except Exception as e:
                    logger.error(f"Event handler error for {event}: {e}")

    # Lifecycle operations

    async def initialize_connector(self, connector_name: str) -> bool:
        """
        Initialize a connector.

        Args:
            connector_name: Name of the connector

        Returns:
            True if initialization successful
        """
        policy = self.get_policy(connector_name)

        try:
            await self._emit_event(
                LifecycleEvent.INITIALIZING,
                connector_name
            )

            # Create connector with timeout
            connector = await asyncio.wait_for(
                self.registry.create_connector(connector_name),
                timeout=policy.max_initialization_time
            )

            if connector:
                await self._emit_event(
                    LifecycleEvent.INITIALIZED,
                    connector_name,
                    connector=connector
                )

                # Auto-connect if policy allows
                if policy.auto_connect:
                    return await self.connect_connector(connector_name)

                return True

        except asyncio.TimeoutError:
            logger.error(f"Initialization timeout for {connector_name}")
            await self._emit_event(
                LifecycleEvent.ERROR,
                connector_name,
                error="Initialization timeout"
            )
        except Exception as e:
            logger.error(f"Initialization failed for {connector_name}: {e}")
            await self._emit_event(
                LifecycleEvent.ERROR,
                connector_name,
                error=str(e)
            )

        return False

    async def connect_connector(self, connector_name: str) -> bool:
        """
        Connect a connector.

        Args:
            connector_name: Name of the connector

        Returns:
            True if connection successful
        """
        connector = self.registry.get_connector(connector_name)
        if not connector:
            logger.error(f"Connector {connector_name} not found")
            return False

        policy = self.get_policy(connector_name)

        try:
            await self._emit_event(
                LifecycleEvent.CONNECTING,
                connector_name,
                from_state=connector.state
            )

            connected = await connector.connect()

            if connected:
                await self._emit_event(
                    LifecycleEvent.CONNECTED,
                    connector_name,
                    from_state=ConnectorState.DISCONNECTED,
                    to_state=ConnectorState.CONNECTED
                )

                # Start health monitoring
                if policy.health_check_interval > 0:
                    task = asyncio.create_task(
                        self._health_monitor(connector_name)
                    )
                    self._tasks.add(task)

                return True

        except Exception as e:
            logger.error(f"Connection failed for {connector_name}: {e}")
            await self._emit_event(
                LifecycleEvent.ERROR,
                connector_name,
                error=str(e)
            )

            # Auto-reconnect if policy allows
            if policy.auto_reconnect:
                await self.reconnect_connector(connector_name)

        return False

    async def reconnect_connector(self, connector_name: str) -> bool:
        """
        Reconnect a connector with retry logic.

        Args:
            connector_name: Name of the connector

        Returns:
            True if reconnection successful
        """
        connector = self.registry.get_connector(connector_name)
        if not connector:
            return False

        policy = self.get_policy(connector_name)

        await self._emit_event(
            LifecycleEvent.RECONNECTING,
            connector_name,
            from_state=connector.state
        )

        for attempt in range(policy.max_reconnect_attempts):
            delay = policy.reconnect_delay * (2 ** attempt)
            logger.info(f"Reconnection attempt {attempt + 1} for {connector_name} in {delay}s")

            await asyncio.sleep(delay)

            if await connector.reconnect():
                await self._emit_event(
                    LifecycleEvent.CONNECTED,
                    connector_name,
                    from_state=ConnectorState.RECONNECTING,
                    to_state=ConnectorState.CONNECTED,
                    attempts=attempt + 1
                )
                return True

        logger.error(f"Failed to reconnect {connector_name} after {policy.max_reconnect_attempts} attempts")
        return False

    async def disconnect_connector(self, connector_name: str) -> None:
        """
        Disconnect a connector.

        Args:
            connector_name: Name of the connector
        """
        connector = self.registry.get_connector(connector_name)
        if not connector:
            return

        policy = self.get_policy(connector_name)

        await self._emit_event(
            LifecycleEvent.DISCONNECTING,
            connector_name,
            from_state=connector.state
        )

        await connector.disconnect()

        await self._emit_event(
            LifecycleEvent.DISCONNECTED,
            connector_name,
            from_state=ConnectorState.CONNECTED,
            to_state=ConnectorState.DISCONNECTED
        )

        # Clean up resources if policy requires
        if policy.resource_cleanup:
            await self._cleanup_resources(connector_name)

    async def shutdown_connector(self, connector_name: str) -> None:
        """
        Shutdown a connector completely.

        Args:
            connector_name: Name of the connector
        """
        policy = self.get_policy(connector_name)

        try:
            # Disconnect first
            await self.disconnect_connector(connector_name)

            # Destroy the connector
            await asyncio.wait_for(
                self.registry.destroy_connector(connector_name),
                timeout=policy.max_shutdown_time
            )

            await self._emit_event(
                LifecycleEvent.SHUTDOWN,
                connector_name
            )

        except asyncio.TimeoutError:
            logger.error(f"Shutdown timeout for {connector_name}")
        except Exception as e:
            logger.error(f"Shutdown error for {connector_name}: {e}")

    # Batch operations

    async def initialize_all(self) -> Dict[str, bool]:
        """
        Initialize all registered connectors.

        Returns:
            Dictionary of connector_name -> success status
        """
        results = {}

        tasks = [
            self.initialize_connector(name)
            for name in self.registry.list_registered()
        ]

        statuses = await asyncio.gather(*tasks, return_exceptions=True)

        for name, status in zip(self.registry.list_registered(), statuses):
            if isinstance(status, Exception):
                logger.error(f"Failed to initialize {name}: {status}")
                results[name] = False
            else:
                results[name] = status

        return results

    async def connect_all(self) -> Dict[str, bool]:
        """
        Connect all initialized connectors.

        Returns:
            Dictionary of connector_name -> success status
        """
        results = {}

        tasks = [
            self.connect_connector(name)
            for name in self.registry.list_registered()
            if self.registry.get_connector(name) is not None
        ]

        statuses = await asyncio.gather(*tasks, return_exceptions=True)

        for name, status in zip(self.registry.list_registered(), statuses):
            if isinstance(status, Exception):
                results[name] = False
            else:
                results[name] = status

        return results

    async def disconnect_all(self) -> None:
        """Disconnect all connected connectors"""
        tasks = [
            self.disconnect_connector(name)
            for name in self.registry.list_active()
        ]

        await asyncio.gather(*tasks, return_exceptions=True)

    async def shutdown_all(self) -> None:
        """Shutdown all connectors"""
        tasks = [
            self.shutdown_connector(name)
            for name in self.registry.list_registered()
        ]

        await asyncio.gather(*tasks, return_exceptions=True)

    # Monitoring

    async def _health_monitor(self, connector_name: str) -> None:
        """
        Monitor connector health.

        Args:
            connector_name: Name of the connector
        """
        policy = self.get_policy(connector_name)

        while self._running:
            try:
                await asyncio.sleep(policy.health_check_interval)

                connector = self.registry.get_connector(connector_name)
                if not connector:
                    break

                status = await connector.health_check()

                await self._emit_event(
                    LifecycleEvent.HEALTHCHECK,
                    connector_name,
                    status=status
                )

                # Handle unhealthy connectors
                if status == HealthStatus.UNHEALTHY and policy.auto_reconnect:
                    await self.reconnect_connector(connector_name)

            except Exception as e:
                logger.error(f"Health monitor error for {connector_name}: {e}")

    # Resource management

    async def _cleanup_resources(self, connector_name: str) -> None:
        """
        Clean up resources for a connector.

        Args:
            connector_name: Name of the connector
        """
        try:
            # Cancel monitoring tasks
            tasks_to_cancel = []
            for task in self._tasks:
                if task.get_name() == f"health_monitor_{connector_name}":
                    tasks_to_cancel.append(task)

            for task in tasks_to_cancel:
                task.cancel()
                self._tasks.discard(task)

            # Clear transition history
            if connector_name in self.transitions:
                del self.transitions[connector_name]

            logger.info(f"Cleaned up resources for {connector_name}")

        except Exception as e:
            logger.error(f"Resource cleanup error for {connector_name}: {e}")

    # Lifecycle orchestration

    async def start(self) -> None:
        """Start the lifecycle manager"""
        if self._running:
            logger.warning("LifecycleManager already running")
            return

        self._running = True
        logger.info("LifecycleManager started")

        # Initialize and connect all connectors
        await self.initialize_all()
        await self.connect_all()

        # Start registry monitoring
        await self.registry.start_monitoring()

        # Wait for shutdown signal
        await self._shutdown_event.wait()

        # Graceful shutdown
        await self.stop()

    async def stop(self) -> None:
        """Stop the lifecycle manager"""
        if not self._running:
            return

        logger.info("Stopping LifecycleManager")
        self._running = False

        # Cancel all tasks
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        # Shutdown all connectors
        await self.shutdown_all()

        # Stop registry monitoring
        await self.registry.stop_monitoring()

        logger.info("LifecycleManager stopped")

    # Context manager support

    @asynccontextmanager
    async def managed_connector(self, connector_name: str):
        """
        Context manager for connector lifecycle.

        Args:
            connector_name: Name of the connector

        Yields:
            Connector instance
        """
        try:
            # Initialize and connect
            await self.initialize_connector(connector_name)
            connector = self.registry.get_connector(connector_name)
            yield connector
        finally:
            # Shutdown on exit
            await self.shutdown_connector(connector_name)

    # State queries

    def get_state(self, connector_name: str) -> Optional[ConnectorState]:
        """
        Get current state of a connector.

        Args:
            connector_name: Name of the connector

        Returns:
            Current state or None
        """
        connector = self.registry.get_connector(connector_name)
        return connector.state if connector else None

    def get_transitions(self, connector_name: str) -> List[LifecycleTransition]:
        """
        Get lifecycle transitions for a connector.

        Args:
            connector_name: Name of the connector

        Returns:
            List of transitions
        """
        return self.transitions.get(connector_name, [])

    def get_lifecycle_status(self) -> Dict[str, Any]:
        """
        Get complete lifecycle status.

        Returns:
            Dictionary with lifecycle status
        """
        status = {
            "running": self._running,
            "connectors": {},
            "policies": {}
        }

        for name in self.registry.list_registered():
            connector = self.registry.get_connector(name)
            status["connectors"][name] = {
                "state": connector.state.value if connector else "uninitialized",
                "health": connector.health_status.value if connector else "unknown",
                "transitions": len(self.transitions.get(name, []))
            }

            policy = self.get_policy(name)
            status["policies"][name] = {
                "auto_connect": policy.auto_connect,
                "auto_reconnect": policy.auto_reconnect,
                "health_check_interval": policy.health_check_interval
            }

        return status

    def __repr__(self) -> str:
        """String representation"""
        active = len(self.registry.list_active())
        total = len(self.registry.list_registered())
        return f"LifecycleManager(active={active}/{total}, running={self._running})"


# Global lifecycle manager instance
lifecycle_manager = LifecycleManager(registry)