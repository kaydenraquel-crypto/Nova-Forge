"""
MCP Client Implementation
Provides async client with WebSocket and TCP support for MCP protocol
"""

import asyncio
import json
import logging
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field
import websockets
from websockets.client import WebSocketClientProtocol
from datetime import datetime
import uuid
from enum import Enum

from .protocol import (
    MCPProtocolHandler,
    JSONRPCRequest,
    JSONRPCResponse,
    JSONRPCNotification,
    MCPCapability,
    ErrorCode,
    JSONRPCError,
    MCPHandshake
)

logger = logging.getLogger(__name__)


class ClientState(Enum):
    """Client connection state"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    AUTHENTICATED = "authenticated"
    ERROR = "error"


@dataclass
class PendingRequest:
    """Represents a pending request waiting for response"""
    request_id: str
    method: str
    future: asyncio.Future
    timestamp: datetime = field(default_factory=datetime.utcnow)
    timeout: float = 30.0


class MCPClient:
    """MCP Protocol Client with WebSocket and TCP support"""

    def __init__(
        self,
        name: str = "mcp-client",
        version: str = "1.0",
        auto_reconnect: bool = True,
        reconnect_delay: float = 5.0,
        request_timeout: float = 30.0
    ):
        self.name = name
        self.version = version
        self.auto_reconnect = auto_reconnect
        self.reconnect_delay = reconnect_delay
        self.request_timeout = request_timeout

        self.protocol_handler = MCPProtocolHandler(name, version)
        self.state = ClientState.DISCONNECTED
        self.websocket: Optional[WebSocketClientProtocol] = None
        self.tcp_reader: Optional[asyncio.StreamReader] = None
        self.tcp_writer: Optional[asyncio.StreamWriter] = None

        # Track pending requests
        self.pending_requests: Dict[str, PendingRequest] = {}

        # Server information
        self.server_capabilities: List[MCPCapability] = []
        self.server_metadata: Dict[str, Any] = {}
        self.connection_id: Optional[str] = None

        # Message handlers
        self.notification_handlers: Dict[str, List[Callable]] = {}
        self.stream_handlers: Dict[str, Callable] = {}

        # Background tasks
        self._receive_task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._timeout_task: Optional[asyncio.Task] = None

        # Setup handlers
        self._setup_handlers()

    def _setup_handlers(self):
        """Setup client-specific handlers"""
        self.protocol_handler.register_method("mcp.handshake", self._handle_handshake_response)
        self.protocol_handler.register_method("mcp.pong", self._handle_pong)
        self.protocol_handler.register_method("stream.data", self._handle_stream_data)

    def register_notification_handler(self, method: str, handler: Callable):
        """Register a handler for notifications"""
        if method not in self.notification_handlers:
            self.notification_handlers[method] = []
        self.notification_handlers[method].append(handler)

    def register_stream_handler(self, stream_id: str, handler: Callable):
        """Register a handler for stream data"""
        self.stream_handlers[stream_id] = handler

    async def connect_websocket(self, uri: str, **kwargs):
        """Connect to MCP server via WebSocket"""
        if self.state != ClientState.DISCONNECTED:
            logger.warning(f"Client is already {self.state.value}")
            return False

        self.state = ClientState.CONNECTING
        logger.info(f"Connecting to WebSocket server at {uri}")

        try:
            self.websocket = await websockets.connect(uri, **kwargs)
            self.state = ClientState.CONNECTED
            logger.info("WebSocket connection established")

            # Start background tasks
            self._start_background_tasks()

            # Perform handshake
            await self._perform_handshake()

            return True

        except Exception as e:
            logger.error(f"Failed to connect via WebSocket: {e}")
            self.state = ClientState.ERROR
            if self.auto_reconnect:
                asyncio.create_task(self._auto_reconnect_websocket(uri, **kwargs))
            return False

    async def connect_tcp(self, host: str, port: int):
        """Connect to MCP server via TCP"""
        if self.state != ClientState.DISCONNECTED:
            logger.warning(f"Client is already {self.state.value}")
            return False

        self.state = ClientState.CONNECTING
        logger.info(f"Connecting to TCP server at {host}:{port}")

        try:
            self.tcp_reader, self.tcp_writer = await asyncio.open_connection(host, port)
            self.state = ClientState.CONNECTED
            logger.info("TCP connection established")

            # Start background tasks
            self._start_background_tasks()

            # Perform handshake
            await self._perform_handshake()

            return True

        except Exception as e:
            logger.error(f"Failed to connect via TCP: {e}")
            self.state = ClientState.ERROR
            if self.auto_reconnect:
                asyncio.create_task(self._auto_reconnect_tcp(host, port))
            return False

    async def _perform_handshake(self):
        """Perform MCP handshake with server"""
        handshake = MCPHandshake(
            protocol_version="1.0",
            capabilities=self.protocol_handler.capabilities,
            metadata={
                "agent_name": self.name,
                "agent_version": self.version,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

        response = await self.request("mcp.handshake", handshake.to_dict())
        if response and "result" in response:
            await self._handle_handshake_response(**response["result"])

    async def _handle_handshake_response(self, **params) -> Dict[str, Any]:
        """Handle handshake response from server"""
        self.server_capabilities = [
            MCPCapability(**cap) for cap in params.get("capabilities", [])
        ]
        self.server_metadata = params.get("metadata", {})
        self.connection_id = self.server_metadata.get("connection_id")

        logger.info(f"Handshake complete. Connection ID: {self.connection_id}")
        logger.info(f"Server capabilities: {[cap.name for cap in self.server_capabilities]}")

        self.state = ClientState.AUTHENTICATED
        return {"handshake_received": True}

    async def _handle_pong(self, **params) -> Dict[str, Any]:
        """Handle pong response"""
        logger.debug(f"Received pong: {params}")
        return {"pong_received": True}

    async def _handle_stream_data(self, **params):
        """Handle incoming stream data"""
        stream_id = params.get("stream_id")
        data = params.get("data")

        if stream_id in self.stream_handlers:
            handler = self.stream_handlers[stream_id]
            if asyncio.iscoroutinefunction(handler):
                await handler(data)
            else:
                handler(data)

    def _start_background_tasks(self):
        """Start background tasks for message handling"""
        if self.websocket:
            self._receive_task = asyncio.create_task(self._receive_websocket())
        elif self.tcp_reader:
            self._receive_task = asyncio.create_task(self._receive_tcp())

        self._heartbeat_task = asyncio.create_task(self._heartbeat())
        self._timeout_task = asyncio.create_task(self._check_timeouts())

    async def _receive_websocket(self):
        """Receive messages from WebSocket"""
        try:
            async for message in self.websocket:
                await self._process_message(message)
        except websockets.exceptions.ConnectionClosed:
            logger.info("WebSocket connection closed")
            await self._handle_disconnect()
        except Exception as e:
            logger.error(f"Error receiving WebSocket messages: {e}")
            await self._handle_disconnect()

    async def _receive_tcp(self):
        """Receive messages from TCP"""
        try:
            while True:
                data = await self.tcp_reader.readline()
                if not data:
                    break

                message = data.decode().strip()
                if message:
                    await self._process_message(message)

        except Exception as e:
            logger.error(f"Error receiving TCP messages: {e}")
            await self._handle_disconnect()

    async def _process_message(self, message: str):
        """Process incoming message"""
        try:
            data = json.loads(message)

            # Handle response to our request
            if "id" in data and data["id"] in self.pending_requests:
                pending = self.pending_requests.pop(data["id"])
                if "result" in data:
                    pending.future.set_result(data["result"])
                elif "error" in data:
                    error = data["error"]
                    pending.future.set_exception(
                        JSONRPCError(error["code"], error["message"], error.get("data"))
                    )

            # Handle notification
            elif "method" in data and "id" not in data:
                method = data["method"]
                params = data.get("params", {})

                # Call registered notification handlers
                if method in self.notification_handlers:
                    for handler in self.notification_handlers[method]:
                        try:
                            if asyncio.iscoroutinefunction(handler):
                                await handler(**params)
                            else:
                                handler(**params)
                        except Exception as e:
                            logger.error(f"Error in notification handler for {method}: {e}")

            # Handle request from server (role reversal)
            elif "method" in data and "id" in data:
                request = JSONRPCRequest.from_dict(data)
                response = await self.protocol_handler.handle_request(request)
                if response:
                    await self._send(response.to_json())

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON received: {e}")
        except Exception as e:
            logger.error(f"Error processing message: {e}")

    async def _send(self, message: str):
        """Send message to server"""
        if self.websocket:
            await self.websocket.send(message)
        elif self.tcp_writer:
            self.tcp_writer.write(message.encode() + b'\n')
            await self.tcp_writer.drain()
        else:
            raise RuntimeError("Not connected to server")

    async def request(self, method: str, params: Optional[Dict[str, Any]] = None,
                     timeout: Optional[float] = None) -> Optional[Any]:
        """Send a request and wait for response"""
        if self.state != ClientState.AUTHENTICATED and method != "mcp.handshake":
            logger.warning(f"Cannot send request: client not authenticated")
            return None

        request = JSONRPCRequest(method=method, params=params)
        future = asyncio.Future()

        # Track pending request
        self.pending_requests[request.id] = PendingRequest(
            request_id=request.id,
            method=method,
            future=future,
            timeout=timeout or self.request_timeout
        )

        # Send request
        try:
            await self._send(request.to_json())

            # Wait for response with timeout
            result = await asyncio.wait_for(
                future,
                timeout=timeout or self.request_timeout
            )
            return {"result": result}

        except asyncio.TimeoutError:
            self.pending_requests.pop(request.id, None)
            logger.error(f"Request {method} timed out")
            return None
        except Exception as e:
            self.pending_requests.pop(request.id, None)
            logger.error(f"Error sending request {method}: {e}")
            return None

    async def notify(self, method: str, params: Optional[Dict[str, Any]] = None):
        """Send a notification (no response expected)"""
        if self.state != ClientState.AUTHENTICATED:
            logger.warning(f"Cannot send notification: client not authenticated")
            return

        notification = JSONRPCNotification(method=method, params=params)
        try:
            await self._send(notification.to_json())
        except Exception as e:
            logger.error(f"Error sending notification {method}: {e}")

    async def subscribe(self, event_type: str) -> bool:
        """Subscribe to server events"""
        response = await self.request("subscribe", {"event_type": event_type})
        if response and response.get("result", {}).get("subscribed"):
            stream_id = response["result"].get("stream_id")
            logger.info(f"Subscribed to {event_type} (stream_id: {stream_id})")
            return True
        return False

    async def unsubscribe(self, event_type: str) -> bool:
        """Unsubscribe from server events"""
        response = await self.request("unsubscribe", {"event_type": event_type})
        if response and response.get("result", {}).get("unsubscribed"):
            logger.info(f"Unsubscribed from {event_type}")
            return True
        return False

    async def start_stream(self, stream_id: str, **params) -> bool:
        """Start a bidirectional stream"""
        response = await self.request("stream.start", {"stream_id": stream_id, **params})
        if response and response.get("result", {}).get("stream_started"):
            logger.info(f"Stream {stream_id} started")
            return True
        return False

    async def send_stream_data(self, stream_id: str, data: Any) -> bool:
        """Send data to a stream"""
        response = await self.request("stream.data", {"stream_id": stream_id, "data": data})
        if response and response.get("result", {}).get("received"):
            return True
        return False

    async def end_stream(self, stream_id: str) -> bool:
        """End a stream"""
        response = await self.request("stream.end", {"stream_id": stream_id})
        if response and response.get("result", {}).get("stream_ended"):
            logger.info(f"Stream {stream_id} ended")
            return True
        return False

    async def _heartbeat(self):
        """Send periodic heartbeat to keep connection alive"""
        while self.state in [ClientState.CONNECTED, ClientState.AUTHENTICATED]:
            try:
                await asyncio.sleep(30)  # Send heartbeat every 30 seconds
                if self.state == ClientState.AUTHENTICATED:
                    await self.request("mcp.ping", timeout=5)
            except Exception as e:
                logger.error(f"Heartbeat failed: {e}")

    async def _check_timeouts(self):
        """Check for timed out requests"""
        while self.state in [ClientState.CONNECTED, ClientState.AUTHENTICATED]:
            try:
                await asyncio.sleep(1)
                now = datetime.utcnow()

                for request_id, pending in list(self.pending_requests.items()):
                    elapsed = (now - pending.timestamp).total_seconds()
                    if elapsed > pending.timeout:
                        self.pending_requests.pop(request_id, None)
                        pending.future.set_exception(
                            JSONRPCError(
                                ErrorCode.TIMEOUT.value,
                                f"Request {pending.method} timed out after {pending.timeout}s"
                            )
                        )

            except Exception as e:
                logger.error(f"Error checking timeouts: {e}")

    async def _handle_disconnect(self):
        """Handle disconnection"""
        self.state = ClientState.DISCONNECTED

        # Cancel pending requests
        for pending in self.pending_requests.values():
            pending.future.set_exception(
                JSONRPCError(
                    ErrorCode.INTERNAL_ERROR.value,
                    "Connection lost"
                )
            )
        self.pending_requests.clear()

        # Cancel background tasks
        if self._receive_task:
            self._receive_task.cancel()
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
        if self._timeout_task:
            self._timeout_task.cancel()

        logger.info("Client disconnected")

    async def _auto_reconnect_websocket(self, uri: str, **kwargs):
        """Auto-reconnect to WebSocket server"""
        while self.auto_reconnect:
            await asyncio.sleep(self.reconnect_delay)
            logger.info(f"Attempting to reconnect to {uri}")
            if await self.connect_websocket(uri, **kwargs):
                break

    async def _auto_reconnect_tcp(self, host: str, port: int):
        """Auto-reconnect to TCP server"""
        while self.auto_reconnect:
            await asyncio.sleep(self.reconnect_delay)
            logger.info(f"Attempting to reconnect to {host}:{port}")
            if await self.connect_tcp(host, port):
                break

    async def disconnect(self):
        """Disconnect from server"""
        self.auto_reconnect = False  # Disable auto-reconnect

        if self.state == ClientState.AUTHENTICATED:
            try:
                await self.notify("mcp.disconnect", {
                    "agent_name": self.name,
                    "reason": "Client disconnecting"
                })
            except Exception:
                pass

        if self.websocket:
            await self.websocket.close()
            self.websocket = None

        if self.tcp_writer:
            self.tcp_writer.close()
            await self.tcp_writer.wait_closed()
            self.tcp_writer = None
            self.tcp_reader = None

        await self._handle_disconnect()

    def add_capability(self, capability: MCPCapability):
        """Add a capability to this client"""
        self.protocol_handler.add_capability(capability)


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    async def main():
        # Create client
        client = MCPClient(name="test-client")

        # Add capabilities
        client.add_capability(MCPCapability(
            name="task_processing",
            version="1.0",
            methods=["task.process", "task.report"],
            description="Task processing capability"
        ))

        # Register notification handler
        def handle_task_notification(**params):
            print(f"Task notification: {params}")

        client.register_notification_handler("task.created", handle_task_notification)

        # Connect to server
        if await client.connect_websocket("ws://localhost:8765"):
            # Send a request
            response = await client.request("echo", {"message": "Hello, MCP!"})
            print(f"Response: {response}")

            # Subscribe to events
            await client.subscribe("task_updates")

            # Wait a bit
            await asyncio.sleep(5)

            # Disconnect
            await client.disconnect()

    asyncio.run(main())