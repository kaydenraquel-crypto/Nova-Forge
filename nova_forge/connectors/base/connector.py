"""
Base Connector Implementation for Nova Forge Agent Communication

This module provides the foundational connector class that all agent connectors
inherit from. It builds on the MCP Protocol to provide high-performance,
resilient agent communication with connection pooling, lifecycle management,
and comprehensive monitoring.
"""

import asyncio
import json
import uuid
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Set, Union, Type
from collections import deque
import logging
from contextlib import asynccontextmanager

# Import MCP Protocol components
from connectors.mcp_core.protocol import JSONRPCRequest, JSONRPCResponse, ErrorCode
from connectors.mcp_core.client import MCPClient
from connectors.mcp_core.messages import MCPMessage, MessageType

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """Simple message wrapper for connector compatibility"""
    type: MessageType
    content: Dict[str, Any]
    metadata: Optional[Dict[str, Any]] = field(default_factory=dict)
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "type": self.type.value if isinstance(self.type, MessageType) else self.type,
            "content": self.content,
            "metadata": self.metadata,
            "message_id": self.message_id,
            "timestamp": self.timestamp.isoformat()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        """Create from dictionary"""
        return cls(
            type=MessageType(data["type"]) if isinstance(data["type"], str) else data["type"],
            content=data.get("content", {}),
            metadata=data.get("metadata", {}),
            message_id=data.get("message_id", str(uuid.uuid4())),
            timestamp=datetime.fromisoformat(data["timestamp"]) if isinstance(data.get("timestamp"), str) else datetime.now()
        )


class ConnectorState(Enum):
    """Connector lifecycle states"""
    UNINITIALIZED = "uninitialized"
    INITIALIZING = "initializing"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    RECONNECTING = "reconnecting"
    ERROR = "error"
    TERMINATED = "terminated"


class HealthStatus(Enum):
    """Connector health status levels"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class ConnectorConfig:
    """Configuration for base connector"""
    name: str
    agent_type: str
    mcp_endpoint: str
    max_connections: int = 10
    min_connections: int = 2
    connection_timeout: float = 30.0
    heartbeat_interval: float = 15.0
    reconnect_attempts: int = 3
    reconnect_delay: float = 5.0
    message_queue_size: int = 1000
    enable_compression: bool = True
    enable_encryption: bool = True
    metrics_enabled: bool = True
    trace_enabled: bool = False
    custom_headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class ConnectionMetrics:
    """Metrics for connection monitoring"""
    messages_sent: int = 0
    messages_received: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    errors_count: int = 0
    reconnect_count: int = 0
    average_latency: float = 0.0
    last_activity: Optional[datetime] = None
    connection_uptime: timedelta = timedelta()

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary"""
        return {
            "messages_sent": self.messages_sent,
            "messages_received": self.messages_received,
            "bytes_sent": self.bytes_sent,
            "bytes_received": self.bytes_received,
            "errors_count": self.errors_count,
            "reconnect_count": self.reconnect_count,
            "average_latency": self.average_latency,
            "last_activity": self.last_activity.isoformat() if self.last_activity else None,
            "connection_uptime": str(self.connection_uptime)
        }


class BaseConnector(ABC):
    """
    Base connector class for all agent connectors.

    Provides:
    - Connection lifecycle management
    - Message queuing and routing
    - Health checks and monitoring
    - Automatic reconnection
    - Metrics collection
    - Error handling and recovery
    """

    def __init__(self, config: ConnectorConfig):
        """Initialize base connector"""
        self.config = config
        self.connector_id = str(uuid.uuid4())
        self.state = ConnectorState.UNINITIALIZED
        self.health_status = HealthStatus.UNKNOWN

        # MCP Client
        self.mcp_client: Optional[MCPClient] = None

        # Connection management
        self._connections: List[MCPClient] = []
        self._active_connections: Set[MCPClient] = set()
        self._connection_semaphore = asyncio.Semaphore(config.max_connections)

        # Message handling
        self._message_queue: deque = deque(maxlen=config.message_queue_size)
        self._pending_responses: Dict[str, asyncio.Future] = {}
        self._message_handlers: Dict[MessageType, List[Callable]] = {}

        # Lifecycle management
        self._running = False
        self._tasks: Set[asyncio.Task] = set()
        self._lock = asyncio.Lock()

        # Metrics and monitoring
        self.metrics = ConnectionMetrics()
        self._latency_samples: deque = deque(maxlen=100)
        self._health_check_task: Optional[asyncio.Task] = None

        # Event callbacks
        self._event_callbacks: Dict[str, List[Callable]] = {
            "on_connect": [],
            "on_disconnect": [],
            "on_error": [],
            "on_message": [],
            "on_health_change": []
        }

        logger.info(f"Initialized {self.__class__.__name__} connector: {self.connector_id}")

    # Abstract methods that must be implemented by subclasses

    @abstractmethod
    async def authenticate(self) -> bool:
        """Authenticate with the agent"""
        pass

    @abstractmethod
    async def get_capabilities(self) -> Dict[str, Any]:
        """Get agent-specific capabilities"""
        pass

    @abstractmethod
    async def validate_message(self, message: Message) -> bool:
        """Validate agent-specific message format"""
        pass

    # Connection lifecycle methods

    async def connect(self) -> bool:
        """
        Establish connection to the agent.

        Returns:
            True if connection successful, False otherwise
        """
        async with self._lock:
            if self.state == ConnectorState.CONNECTED:
                logger.warning(f"Connector {self.connector_id} already connected")
                return True

            try:
                self.state = ConnectorState.INITIALIZING
                logger.info(f"Connecting {self.config.name} to {self.config.mcp_endpoint}")

                # Create MCP client
                self.mcp_client = MCPClient(
                    server_url=self.config.mcp_endpoint,
                    client_name=self.config.name
                )

                # Connect to MCP server
                connected = await self.mcp_client.connect()
                if not connected:
                    raise ConnectionError("Failed to connect to MCP server")

                # Authenticate
                authenticated = await self.authenticate()
                if not authenticated:
                    raise ConnectionError("Authentication failed")

                # Initialize connection pool
                await self._initialize_connection_pool()

                # Start background tasks
                await self._start_background_tasks()

                self.state = ConnectorState.CONNECTED
                self.health_status = HealthStatus.HEALTHY
                self.metrics.last_activity = datetime.now()

                await self._trigger_event("on_connect", self)
                logger.info(f"Successfully connected {self.config.name}")

                return True

            except Exception as e:
                logger.error(f"Connection failed for {self.config.name}: {e}")
                self.state = ConnectorState.ERROR
                self.health_status = HealthStatus.UNHEALTHY
                self.metrics.errors_count += 1
                await self._trigger_event("on_error", e)
                return False

    async def disconnect(self) -> None:
        """Disconnect from the agent"""
        async with self._lock:
            if self.state == ConnectorState.DISCONNECTED:
                return

            logger.info(f"Disconnecting {self.config.name}")
            self.state = ConnectorState.DISCONNECTED
            self._running = False

            # Cancel background tasks
            for task in self._tasks:
                task.cancel()
            await asyncio.gather(*self._tasks, return_exceptions=True)
            self._tasks.clear()

            # Close connections
            for conn in self._connections:
                try:
                    await conn.disconnect()
                except Exception as e:
                    logger.error(f"Error closing connection: {e}")
            self._connections.clear()
            self._active_connections.clear()

            # Close main MCP client
            if self.mcp_client:
                await self.mcp_client.disconnect()
                self.mcp_client = None

            await self._trigger_event("on_disconnect", self)
            logger.info(f"Disconnected {self.config.name}")

    async def reconnect(self) -> bool:
        """
        Reconnect to the agent with exponential backoff.

        Returns:
            True if reconnection successful, False otherwise
        """
        if self.state == ConnectorState.CONNECTED:
            return True

        self.state = ConnectorState.RECONNECTING

        for attempt in range(self.config.reconnect_attempts):
            delay = self.config.reconnect_delay * (2 ** attempt)
            logger.info(f"Reconnection attempt {attempt + 1}/{self.config.reconnect_attempts} in {delay}s")

            await asyncio.sleep(delay)

            if await self.connect():
                self.metrics.reconnect_count += 1
                return True

        logger.error(f"Failed to reconnect after {self.config.reconnect_attempts} attempts")
        self.state = ConnectorState.ERROR
        self.health_status = HealthStatus.UNHEALTHY
        return False

    # Message handling methods

    async def send_message(
        self,
        message: Message,
        timeout: Optional[float] = None,
        wait_response: bool = False
    ) -> Optional[Message]:
        """
        Send a message to the agent.

        Args:
            message: Message to send
            timeout: Optional timeout for response
            wait_response: Whether to wait for response

        Returns:
            Response message if wait_response is True, None otherwise
        """
        if self.state != ConnectorState.CONNECTED:
            raise ConnectionError(f"Connector not connected (state: {self.state})")

        # Validate message
        if not await self.validate_message(message):
            raise ValueError("Invalid message format")

        # Add to queue if at capacity
        if len(self._pending_responses) >= self.config.message_queue_size:
            self._message_queue.append(message)
            logger.warning(f"Message queued (queue size: {len(self._message_queue)})")
            return None

        # Track metrics
        start_time = time.time()
        self.metrics.messages_sent += 1
        self.metrics.bytes_sent += len(json.dumps(message.to_dict()))

        try:
            # Send via MCP client
            response = await self.mcp_client.send_message(
                message_type=message.type,
                content=message.content,
                metadata=message.metadata
            )

            # Update metrics
            latency = time.time() - start_time
            self._latency_samples.append(latency)
            self.metrics.average_latency = sum(self._latency_samples) / len(self._latency_samples)
            self.metrics.last_activity = datetime.now()

            if response and wait_response:
                self.metrics.messages_received += 1
                self.metrics.bytes_received += len(json.dumps(response))
                return Message.from_dict(response)

            return None

        except asyncio.TimeoutError:
            logger.error(f"Message timeout after {timeout}s")
            self.metrics.errors_count += 1
            raise
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            self.metrics.errors_count += 1

            # Trigger reconnection if needed
            if self._should_reconnect(e):
                asyncio.create_task(self.reconnect())

            raise

    async def receive_message(self) -> Optional[Message]:
        """Receive a message from the agent"""
        if self.state != ConnectorState.CONNECTED:
            return None

        try:
            # Receive from MCP client
            data = await self.mcp_client.receive_message()
            if data:
                message = Message.from_dict(data)
                self.metrics.messages_received += 1
                self.metrics.bytes_received += len(json.dumps(data))
                self.metrics.last_activity = datetime.now()

                # Trigger message handlers
                await self._handle_message(message)

                return message

        except Exception as e:
            logger.error(f"Error receiving message: {e}")
            self.metrics.errors_count += 1
            return None

    def register_handler(self, message_type: MessageType, handler: Callable) -> None:
        """Register a message handler for specific message type"""
        if message_type not in self._message_handlers:
            self._message_handlers[message_type] = []
        self._message_handlers[message_type].append(handler)
        logger.debug(f"Registered handler for {message_type}")

    # Health monitoring methods

    async def health_check(self) -> HealthStatus:
        """
        Perform health check on the connector.

        Returns:
            Current health status
        """
        try:
            if self.state != ConnectorState.CONNECTED:
                self.health_status = HealthStatus.UNHEALTHY
                return self.health_status

            # Check MCP client health
            if not self.mcp_client or not await self.mcp_client.is_connected():
                self.health_status = HealthStatus.UNHEALTHY
                return self.health_status

            # Check metrics
            if self.metrics.errors_count > 10:
                self.health_status = HealthStatus.DEGRADED
            elif self.metrics.average_latency > 1.0:  # 1 second
                self.health_status = HealthStatus.DEGRADED
            elif self.metrics.last_activity and \
                 (datetime.now() - self.metrics.last_activity).seconds > 60:
                self.health_status = HealthStatus.DEGRADED
            else:
                self.health_status = HealthStatus.HEALTHY

            return self.health_status

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            self.health_status = HealthStatus.UNKNOWN
            return self.health_status

    async def get_metrics(self) -> Dict[str, Any]:
        """Get current connector metrics"""
        return {
            "connector_id": self.connector_id,
            "name": self.config.name,
            "agent_type": self.config.agent_type,
            "state": self.state.value,
            "health_status": self.health_status.value,
            "connections": {
                "active": len(self._active_connections),
                "total": len(self._connections),
                "max": self.config.max_connections
            },
            "queue": {
                "size": len(self._message_queue),
                "pending_responses": len(self._pending_responses)
            },
            "metrics": self.metrics.to_dict()
        }

    # Connection pool management

    async def _initialize_connection_pool(self) -> None:
        """Initialize the connection pool"""
        logger.info(f"Initializing connection pool (min: {self.config.min_connections})")

        for i in range(self.config.min_connections):
            conn = await self._create_connection()
            if conn:
                self._connections.append(conn)
                self._active_connections.add(conn)

        logger.info(f"Connection pool initialized with {len(self._connections)} connections")

    async def _create_connection(self) -> Optional[MCPClient]:
        """Create a new pooled connection"""
        try:
            conn = MCPClient(
                server_url=self.config.mcp_endpoint,
                client_name=f"{self.config.name}_pool_{len(self._connections)}"
            )

            if await conn.connect():
                return conn
            return None

        except Exception as e:
            logger.error(f"Failed to create pooled connection: {e}")
            return None

    @asynccontextmanager
    async def get_connection(self):
        """Get a connection from the pool"""
        async with self._connection_semaphore:
            # Try to get an available connection
            available = self._active_connections - set(self._connections)
            if available:
                conn = available.pop()
            else:
                # Create new connection if below max
                if len(self._connections) < self.config.max_connections:
                    conn = await self._create_connection()
                    if conn:
                        self._connections.append(conn)
                else:
                    # Wait for available connection
                    while not available:
                        await asyncio.sleep(0.1)
                        available = self._active_connections - set(self._connections)
                    conn = available.pop()

            try:
                yield conn
            finally:
                self._active_connections.add(conn)

    # Background tasks

    async def _start_background_tasks(self) -> None:
        """Start background monitoring and maintenance tasks"""
        self._running = True

        # Health check task
        self._health_check_task = asyncio.create_task(self._health_check_loop())
        self._tasks.add(self._health_check_task)

        # Message processing task
        message_task = asyncio.create_task(self._process_message_queue())
        self._tasks.add(message_task)

        # Heartbeat task
        heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        self._tasks.add(heartbeat_task)

        logger.info("Background tasks started")

    async def _health_check_loop(self) -> None:
        """Periodic health check loop"""
        while self._running:
            try:
                old_status = self.health_status
                new_status = await self.health_check()

                if old_status != new_status:
                    logger.info(f"Health status changed: {old_status} -> {new_status}")
                    await self._trigger_event("on_health_change", old_status, new_status)

                await asyncio.sleep(30)  # Check every 30 seconds

            except Exception as e:
                logger.error(f"Health check loop error: {e}")
                await asyncio.sleep(30)

    async def _process_message_queue(self) -> None:
        """Process queued messages"""
        while self._running:
            try:
                if self._message_queue and self.state == ConnectorState.CONNECTED:
                    message = self._message_queue.popleft()
                    await self.send_message(message)

                await asyncio.sleep(0.1)

            except Exception as e:
                logger.error(f"Message queue processing error: {e}")
                await asyncio.sleep(1)

    async def _heartbeat_loop(self) -> None:
        """Send periodic heartbeat messages"""
        while self._running:
            try:
                if self.state == ConnectorState.CONNECTED:
                    heartbeat = Message(
                        type=MessageType.REQUEST,
                        content={"action": "heartbeat"},
                        metadata={"timestamp": datetime.now().isoformat()}
                    )
                    await self.send_message(heartbeat)

                await asyncio.sleep(self.config.heartbeat_interval)

            except Exception as e:
                logger.error(f"Heartbeat error: {e}")
                await asyncio.sleep(self.config.heartbeat_interval)

    # Event handling

    def on(self, event: str, callback: Callable) -> None:
        """Register an event callback"""
        if event in self._event_callbacks:
            self._event_callbacks[event].append(callback)

    async def _trigger_event(self, event: str, *args, **kwargs) -> None:
        """Trigger event callbacks"""
        if event in self._event_callbacks:
            for callback in self._event_callbacks[event]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(*args, **kwargs)
                    else:
                        callback(*args, **kwargs)
                except Exception as e:
                    logger.error(f"Event callback error for {event}: {e}")

    async def _handle_message(self, message: Message) -> None:
        """Handle received message"""
        # Trigger generic message event
        await self._trigger_event("on_message", message)

        # Trigger type-specific handlers
        if message.type in self._message_handlers:
            for handler in self._message_handlers[message.type]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(message)
                    else:
                        handler(message)
                except Exception as e:
                    logger.error(f"Message handler error: {e}")

    # Utility methods

    def _should_reconnect(self, error: Exception) -> bool:
        """Determine if automatic reconnection should be attempted"""
        # Reconnect on connection errors
        if isinstance(error, (ConnectionError, ConnectionResetError, BrokenPipeError)):
            return True

        # Check error message for known patterns
        error_msg = str(error).lower()
        reconnect_patterns = ["connection", "timeout", "reset", "broken", "closed"]

        return any(pattern in error_msg for pattern in reconnect_patterns)

    async def __aenter__(self):
        """Async context manager entry"""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.disconnect()

    def __repr__(self) -> str:
        """String representation"""
        return (f"{self.__class__.__name__}("
                f"name='{self.config.name}', "
                f"state={self.state.value}, "
                f"health={self.health_status.value})")