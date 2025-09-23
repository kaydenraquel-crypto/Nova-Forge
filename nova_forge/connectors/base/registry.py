"""
Connector Registry for Nova Forge

Manages registration, discovery, and lifecycle of all agent connectors.
Provides a centralized registry for connector management and coordination.
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Type, Any, Set
from dataclasses import dataclass, field
from enum import Enum
import json

from .connector import BaseConnector, ConnectorConfig, ConnectorState, HealthStatus

logger = logging.getLogger(__name__)


class RegistryError(Exception):
    """Registry-specific exceptions"""
    pass


@dataclass
class ConnectorRegistration:
    """Registration information for a connector"""
    connector_class: Type[BaseConnector]
    config: ConnectorConfig
    instance: Optional[BaseConnector] = None
    registered_at: datetime = field(default_factory=datetime.now)
    last_health_check: Optional[datetime] = None
    health_status: HealthStatus = HealthStatus.UNKNOWN
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert registration to dictionary"""
        return {
            "name": self.config.name,
            "agent_type": self.config.agent_type,
            "state": self.instance.state.value if self.instance else "uninitialized",
            "health_status": self.health_status.value,
            "registered_at": self.registered_at.isoformat(),
            "last_health_check": self.last_health_check.isoformat() if self.last_health_check else None,
            "metadata": self.metadata
        }


class ConnectorRegistry:
    """
    Central registry for managing all agent connectors.

    Features:
    - Dynamic connector registration
    - Connector discovery and lookup
    - Lifecycle management
    - Health monitoring
    - Load balancing
    - Failover support
    """

    _instance: Optional['ConnectorRegistry'] = None
    _lock = asyncio.Lock()

    def __new__(cls) -> 'ConnectorRegistry':
        """Singleton pattern for global registry"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the connector registry"""
        if self._initialized:
            return

        self._registrations: Dict[str, ConnectorRegistration] = {}
        self._type_index: Dict[str, List[str]] = {}  # agent_type -> [connector_names]
        self._active_connectors: Set[str] = set()
        self._health_monitor_task: Optional[asyncio.Task] = None
        self._running = False
        self._initialized = True

        logger.info("ConnectorRegistry initialized")

    # Registration methods

    def register(
        self,
        connector_class: Type[BaseConnector],
        config: ConnectorConfig,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Register a connector class with the registry.

        Args:
            connector_class: The connector class to register
            config: Configuration for the connector
            metadata: Optional metadata for the connector

        Raises:
            RegistryError: If connector already registered
        """
        if config.name in self._registrations:
            raise RegistryError(f"Connector '{config.name}' already registered")

        registration = ConnectorRegistration(
            connector_class=connector_class,
            config=config,
            metadata=metadata or {}
        )

        self._registrations[config.name] = registration

        # Update type index
        if config.agent_type not in self._type_index:
            self._type_index[config.agent_type] = []
        self._type_index[config.agent_type].append(config.name)

        logger.info(f"Registered connector: {config.name} (type: {config.agent_type})")

    def unregister(self, name: str) -> None:
        """
        Unregister a connector from the registry.

        Args:
            name: Name of the connector to unregister
        """
        if name not in self._registrations:
            logger.warning(f"Connector '{name}' not found in registry")
            return

        registration = self._registrations[name]

        # Remove from type index
        if registration.config.agent_type in self._type_index:
            self._type_index[registration.config.agent_type].remove(name)
            if not self._type_index[registration.config.agent_type]:
                del self._type_index[registration.config.agent_type]

        # Remove from active set
        self._active_connectors.discard(name)

        # Remove registration
        del self._registrations[name]

        logger.info(f"Unregistered connector: {name}")

    # Connector lifecycle management

    async def create_connector(self, name: str) -> BaseConnector:
        """
        Create and initialize a connector instance.

        Args:
            name: Name of the connector to create

        Returns:
            Initialized connector instance

        Raises:
            RegistryError: If connector not found or creation fails
        """
        if name not in self._registrations:
            raise RegistryError(f"Connector '{name}' not registered")

        registration = self._registrations[name]

        if registration.instance:
            logger.warning(f"Connector '{name}' already instantiated")
            return registration.instance

        try:
            # Create connector instance
            connector = registration.connector_class(registration.config)
            registration.instance = connector

            # Connect to agent
            connected = await connector.connect()
            if not connected:
                raise RegistryError(f"Failed to connect connector '{name}'")

            self._active_connectors.add(name)
            registration.health_status = HealthStatus.HEALTHY

            logger.info(f"Created and connected connector: {name}")
            return connector

        except Exception as e:
            logger.error(f"Failed to create connector '{name}': {e}")
            registration.health_status = HealthStatus.UNHEALTHY
            raise RegistryError(f"Connector creation failed: {e}")

    async def destroy_connector(self, name: str) -> None:
        """
        Destroy a connector instance.

        Args:
            name: Name of the connector to destroy
        """
        if name not in self._registrations:
            logger.warning(f"Connector '{name}' not found")
            return

        registration = self._registrations[name]

        if registration.instance:
            try:
                await registration.instance.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting connector '{name}': {e}")

            registration.instance = None

        self._active_connectors.discard(name)
        registration.health_status = HealthStatus.UNKNOWN

        logger.info(f"Destroyed connector: {name}")

    # Discovery and lookup

    def get_connector(self, name: str) -> Optional[BaseConnector]:
        """
        Get a connector instance by name.

        Args:
            name: Name of the connector

        Returns:
            Connector instance or None if not found
        """
        if name in self._registrations:
            return self._registrations[name].instance
        return None

    def get_connectors_by_type(self, agent_type: str) -> List[BaseConnector]:
        """
        Get all connectors of a specific agent type.

        Args:
            agent_type: Type of agent

        Returns:
            List of connector instances
        """
        connectors = []
        if agent_type in self._type_index:
            for name in self._type_index[agent_type]:
                if name in self._registrations:
                    instance = self._registrations[name].instance
                    if instance:
                        connectors.append(instance)
        return connectors

    def get_all_connectors(self) -> Dict[str, BaseConnector]:
        """
        Get all active connector instances.

        Returns:
            Dictionary of name -> connector instance
        """
        return {
            name: reg.instance
            for name, reg in self._registrations.items()
            if reg.instance is not None
        }

    def list_registered(self) -> List[str]:
        """
        List all registered connector names.

        Returns:
            List of registered connector names
        """
        return list(self._registrations.keys())

    def list_active(self) -> List[str]:
        """
        List all active connector names.

        Returns:
            List of active connector names
        """
        return list(self._active_connectors)

    # Health monitoring

    async def check_health(self, name: str) -> HealthStatus:
        """
        Check health of a specific connector.

        Args:
            name: Name of the connector

        Returns:
            Health status
        """
        if name not in self._registrations:
            return HealthStatus.UNKNOWN

        registration = self._registrations[name]

        if not registration.instance:
            registration.health_status = HealthStatus.UNKNOWN
            return HealthStatus.UNKNOWN

        try:
            status = await registration.instance.health_check()
            registration.health_status = status
            registration.last_health_check = datetime.now()
            return status

        except Exception as e:
            logger.error(f"Health check failed for '{name}': {e}")
            registration.health_status = HealthStatus.UNHEALTHY
            return HealthStatus.UNHEALTHY

    async def check_all_health(self) -> Dict[str, HealthStatus]:
        """
        Check health of all active connectors.

        Returns:
            Dictionary of name -> health status
        """
        results = {}

        tasks = [
            self.check_health(name)
            for name in self._active_connectors
        ]

        statuses = await asyncio.gather(*tasks, return_exceptions=True)

        for name, status in zip(self._active_connectors, statuses):
            if isinstance(status, Exception):
                results[name] = HealthStatus.UNHEALTHY
            else:
                results[name] = status

        return results

    # Load balancing and selection

    def select_healthy_connector(self, agent_type: str) -> Optional[BaseConnector]:
        """
        Select a healthy connector of the specified type.

        Args:
            agent_type: Type of agent

        Returns:
            Healthy connector instance or None
        """
        if agent_type not in self._type_index:
            return None

        for name in self._type_index[agent_type]:
            if name in self._registrations:
                registration = self._registrations[name]
                if (registration.instance and
                    registration.health_status == HealthStatus.HEALTHY):
                    return registration.instance

        return None

    def select_least_loaded(self, agent_type: str) -> Optional[BaseConnector]:
        """
        Select the least loaded connector of the specified type.

        Args:
            agent_type: Type of agent

        Returns:
            Least loaded connector instance or None
        """
        connectors = self.get_connectors_by_type(agent_type)
        if not connectors:
            return None

        # Sort by message queue size (simplistic load metric)
        def get_load(connector: BaseConnector) -> int:
            try:
                metrics = asyncio.run(connector.get_metrics())
                return metrics.get("queue", {}).get("size", 0)
            except:
                return float('inf')

        return min(connectors, key=get_load)

    # Monitoring and management

    async def start_monitoring(self, interval: float = 30.0) -> None:
        """
        Start health monitoring for all connectors.

        Args:
            interval: Check interval in seconds
        """
        if self._running:
            logger.warning("Monitoring already running")
            return

        self._running = True
        self._health_monitor_task = asyncio.create_task(
            self._health_monitor_loop(interval)
        )
        logger.info(f"Started health monitoring (interval: {interval}s)")

    async def stop_monitoring(self) -> None:
        """Stop health monitoring"""
        self._running = False

        if self._health_monitor_task:
            self._health_monitor_task.cancel()
            try:
                await self._health_monitor_task
            except asyncio.CancelledError:
                pass
            self._health_monitor_task = None

        logger.info("Stopped health monitoring")

    async def _health_monitor_loop(self, interval: float) -> None:
        """Health monitoring loop"""
        while self._running:
            try:
                health_status = await self.check_all_health()

                # Log unhealthy connectors
                for name, status in health_status.items():
                    if status != HealthStatus.HEALTHY:
                        logger.warning(f"Connector '{name}' is {status.value}")

                        # Attempt recovery for unhealthy connectors
                        if status == HealthStatus.UNHEALTHY:
                            await self._attempt_recovery(name)

                await asyncio.sleep(interval)

            except Exception as e:
                logger.error(f"Health monitoring error: {e}")
                await asyncio.sleep(interval)

    async def _attempt_recovery(self, name: str) -> None:
        """
        Attempt to recover an unhealthy connector.

        Args:
            name: Name of the connector to recover
        """
        logger.info(f"Attempting recovery for connector '{name}'")

        registration = self._registrations.get(name)
        if not registration or not registration.instance:
            return

        try:
            # Try to reconnect
            reconnected = await registration.instance.reconnect()
            if reconnected:
                registration.health_status = HealthStatus.HEALTHY
                logger.info(f"Successfully recovered connector '{name}'")
            else:
                # If reconnection fails, recreate the connector
                await self.destroy_connector(name)
                await self.create_connector(name)
                logger.info(f"Recreated connector '{name}'")

        except Exception as e:
            logger.error(f"Recovery failed for connector '{name}': {e}")
            registration.health_status = HealthStatus.UNHEALTHY

    # Statistics and reporting

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get registry statistics.

        Returns:
            Dictionary of statistics
        """
        total_registered = len(self._registrations)
        total_active = len(self._active_connectors)

        health_counts = {
            "healthy": 0,
            "degraded": 0,
            "unhealthy": 0,
            "unknown": 0
        }

        type_counts = {}

        for registration in self._registrations.values():
            # Count health status
            status_key = registration.health_status.value
            health_counts[status_key] = health_counts.get(status_key, 0) + 1

            # Count by type
            agent_type = registration.config.agent_type
            type_counts[agent_type] = type_counts.get(agent_type, 0) + 1

        return {
            "total_registered": total_registered,
            "total_active": total_active,
            "health_distribution": health_counts,
            "type_distribution": type_counts,
            "monitoring_active": self._running
        }

    def get_registry_status(self) -> Dict[str, Any]:
        """
        Get complete registry status.

        Returns:
            Dictionary with full registry status
        """
        connectors_status = []

        for name, registration in self._registrations.items():
            status = registration.to_dict()
            if registration.instance:
                try:
                    metrics = asyncio.run(registration.instance.get_metrics())
                    status["metrics"] = metrics
                except:
                    status["metrics"] = None
            connectors_status.append(status)

        return {
            "statistics": self.get_statistics(),
            "connectors": connectors_status,
            "timestamp": datetime.now().isoformat()
        }

    # Cleanup

    async def shutdown(self) -> None:
        """Shutdown the registry and all connectors"""
        logger.info("Shutting down ConnectorRegistry")

        # Stop monitoring
        await self.stop_monitoring()

        # Disconnect all connectors
        tasks = [
            self.destroy_connector(name)
            for name in list(self._active_connectors)
        ]
        await asyncio.gather(*tasks, return_exceptions=True)

        # Clear registry
        self._registrations.clear()
        self._type_index.clear()
        self._active_connectors.clear()

        logger.info("ConnectorRegistry shutdown complete")

    def __repr__(self) -> str:
        """String representation"""
        return (f"ConnectorRegistry("
                f"registered={len(self._registrations)}, "
                f"active={len(self._active_connectors)})")


# Global registry instance
registry = ConnectorRegistry()