"""
MCP Server Implementation
Provides async server with WebSocket and TCP support for MCP protocol
"""

import asyncio
import json
import logging
from typing import Dict, Any, Optional, Set, Callable, List
from dataclasses import dataclass, field
import websockets
from websockets.server import WebSocketServerProtocol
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
    JSONRPCError
)

logger = logging.getLogger(__name__)


class ConnectionState(Enum):
    """Connection state enum"""
    CONNECTING = "connecting"
    CONNECTED = "connected"
    AUTHENTICATED = "authenticated"
    DISCONNECTING = "disconnecting"
    DISCONNECTED = "disconnected"


@dataclass
class ClientConnection:
    """Represents a connected client"""
    id: str
    websocket: Optional[WebSocketServerProtocol] = None
    tcp_writer: Optional[asyncio.StreamWriter] = None
    state: ConnectionState = ConnectionState.CONNECTING
    agent_name: Optional[str] = None
    capabilities: List[MCPCapability] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    connected_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)

    @property
    def is_websocket(self) -> bool:
        return self.websocket is not None

    @property
    def is_tcp(self) -> bool:
        return self.tcp_writer is not None

    async def send(self, message: str):
        """Send message to client"""
        self.last_activity = datetime.utcnow()

        if self.websocket:
            await self.websocket.send(message)
        elif self.tcp_writer:
            self.tcp_writer.write(message.encode() + b'\n')
            await self.tcp_writer.drain()

    async def close(self):
        """Close the connection"""
        self.state = ConnectionState.DISCONNECTING

        if self.websocket:
            await self.websocket.close()
        elif self.tcp_writer:
            self.tcp_writer.close()
            await self.tcp_writer.wait_closed()

        self.state = ConnectionState.DISCONNECTED


class MCPServer:
    """MCP Protocol Server with WebSocket and TCP support"""

    def __init__(
        self,
        name: str = "mcp-server",
        version: str = "1.0",
        host: str = "localhost",
        websocket_port: int = 8765,
        tcp_port: Optional[int] = None,
        auth_handler: Optional[Callable] = None,
        enable_streaming: bool = True
    ):
        self.name = name
        self.version = version
        self.host = host
        self.websocket_port = websocket_port
        self.tcp_port = tcp_port
        self.auth_handler = auth_handler
        self.enable_streaming = enable_streaming

        self.protocol_handler = MCPProtocolHandler(name, version)
        self.connections: Dict[str, ClientConnection] = {}
        self.running = False
        self.websocket_server = None
        self.tcp_server = None

        # Event streams for bidirectional communication
        self.event_streams: Dict[str, asyncio.Queue] = {}

        # Register server-specific handlers
        self._setup_handlers()

    def _setup_handlers(self):
        """Setup server-specific method handlers"""
        self.protocol_handler.register_method("authenticate", self._handle_authenticate)
        self.protocol_handler.register_method("subscribe", self._handle_subscribe)
        self.protocol_handler.register_method("unsubscribe", self._handle_unsubscribe)
        self.protocol_handler.register_method("stream.start", self._handle_stream_start)
        self.protocol_handler.register_method("stream.data", self._handle_stream_data)
        self.protocol_handler.register_method("stream.end", self._handle_stream_end)

    def register_handler(self, method: str, handler: Callable):
        """Register a custom method handler"""
        self.protocol_handler.register_method(method, handler)

    def add_capability(self, capability: MCPCapability):
        """Add a capability to the server"""
        self.protocol_handler.add_capability(capability)

    async def _handle_authenticate(self, connection_id: str, **credentials) -> Dict[str, Any]:
        """Handle authentication request"""
        if self.auth_handler:
            success = await self.auth_handler(connection_id, credentials)
        else:
            success = True  # No auth required

        if success:
            connection = self.connections.get(connection_id)
            if connection:
                connection.state = ConnectionState.AUTHENTICATED
                return {"authenticated": True, "message": "Authentication successful"}

        raise JSONRPCError(
            ErrorCode.PERMISSION_DENIED.value,
            "Authentication failed"
        )

    async def _handle_subscribe(self, connection_id: str, event_type: str) -> Dict[str, Any]:
        """Handle event subscription"""
        if not self.enable_streaming:
            raise JSONRPCError(
                ErrorCode.CAPABILITY_NOT_SUPPORTED.value,
                "Streaming not enabled"
            )

        # Create event queue for this connection if not exists
        stream_key = f"{connection_id}:{event_type}"
        if stream_key not in self.event_streams:
            self.event_streams[stream_key] = asyncio.Queue()

        return {
            "subscribed": True,
            "event_type": event_type,
            "stream_id": stream_key
        }

    async def _handle_unsubscribe(self, connection_id: str, event_type: str) -> Dict[str, Any]:
        """Handle event unsubscription"""
        stream_key = f"{connection_id}:{event_type}"
        if stream_key in self.event_streams:
            del self.event_streams[stream_key]

        return {
            "unsubscribed": True,
            "event_type": event_type
        }

    async def _handle_stream_start(self, stream_id: str, **params) -> Dict[str, Any]:
        """Handle stream start request"""
        if not self.enable_streaming:
            raise JSONRPCError(
                ErrorCode.CAPABILITY_NOT_SUPPORTED.value,
                "Streaming not enabled"
            )

        # Initialize stream
        if stream_id not in self.event_streams:
            self.event_streams[stream_id] = asyncio.Queue()

        return {
            "stream_started": True,
            "stream_id": stream_id,
            "parameters": params
        }

    async def _handle_stream_data(self, stream_id: str, data: Any) -> Dict[str, Any]:
        """Handle incoming stream data"""
        if stream_id in self.event_streams:
            await self.event_streams[stream_id].put(data)
            return {"received": True, "stream_id": stream_id}

        raise JSONRPCError(
            ErrorCode.RESOURCE_NOT_FOUND.value,
            f"Stream {stream_id} not found"
        )

    async def _handle_stream_end(self, stream_id: str) -> Dict[str, Any]:
        """Handle stream end request"""
        if stream_id in self.event_streams:
            await self.event_streams[stream_id].put(None)  # Signal end of stream
            del self.event_streams[stream_id]
            return {"stream_ended": True, "stream_id": stream_id}

        return {"stream_ended": False, "stream_id": stream_id, "reason": "Stream not found"}

    async def broadcast(self, method: str, params: Optional[Dict[str, Any]] = None,
                       exclude: Optional[Set[str]] = None):
        """Broadcast a notification to all connected clients"""
        notification = JSONRPCNotification(method=method, params=params)
        message = notification.to_json()

        tasks = []
        for conn_id, connection in self.connections.items():
            if exclude and conn_id in exclude:
                continue
            if connection.state == ConnectionState.AUTHENTICATED:
                tasks.append(connection.send(message))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def send_to_client(self, connection_id: str, method: str,
                            params: Optional[Dict[str, Any]] = None) -> Optional[Any]:
        """Send a request to a specific client and wait for response"""
        connection = self.connections.get(connection_id)
        if not connection or connection.state != ConnectionState.AUTHENTICATED:
            logger.warning(f"Cannot send to client {connection_id}: not connected or not authenticated")
            return None

        request = JSONRPCRequest(method=method, params=params)
        await connection.send(request.to_json())

        # For simplicity, return immediately
        # In production, would track pending requests and match responses
        return None

    async def handle_websocket_client(self, websocket: WebSocketServerProtocol, path: str):
        """Handle WebSocket client connection"""
        connection_id = str(uuid.uuid4())
        connection = ClientConnection(id=connection_id, websocket=websocket)
        self.connections[connection_id] = connection

        logger.info(f"WebSocket client {connection_id} connected from {websocket.remote_address}")

        try:
            connection.state = ConnectionState.CONNECTED

            # Send initial handshake
            handshake_request = JSONRPCRequest(
                method="mcp.handshake",
                params={
                    "protocol_version": "1.0",
                    "capabilities": [cap.to_dict() for cap in self.protocol_handler.capabilities],
                    "metadata": {
                        "server_name": self.name,
                        "server_version": self.version,
                        "connection_id": connection_id
                    }
                }
            )
            await connection.send(handshake_request.to_json())

            # Handle messages
            async for message in websocket:
                try:
                    # Inject connection_id into params for context
                    data = json.loads(message)
                    if isinstance(data, dict) and "params" in data:
                        if isinstance(data["params"], dict):
                            data["params"]["connection_id"] = connection_id
                        message = json.dumps(data)

                    response = await self.protocol_handler.handle_message(message)
                    if response:
                        await connection.send(response)

                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON from {connection_id}: {e}")
                    error_response = JSONRPCResponse.error(
                        None,
                        ErrorCode.PARSE_ERROR.value,
                        str(e)
                    )
                    await connection.send(error_response.to_json())
                except Exception as e:
                    logger.error(f"Error handling message from {connection_id}: {e}")
                    error_response = JSONRPCResponse.error(
                        None,
                        ErrorCode.INTERNAL_ERROR.value,
                        str(e)
                    )
                    await connection.send(error_response.to_json())

        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket client {connection_id} disconnected")
        except Exception as e:
            logger.error(f"Error in WebSocket handler for {connection_id}: {e}")
        finally:
            await self._cleanup_connection(connection_id)

    async def handle_tcp_client(self, reader: asyncio.StreamReader,
                               writer: asyncio.StreamWriter):
        """Handle TCP client connection"""
        connection_id = str(uuid.uuid4())
        connection = ClientConnection(id=connection_id, tcp_writer=writer)
        self.connections[connection_id] = connection

        addr = writer.get_extra_info('peername')
        logger.info(f"TCP client {connection_id} connected from {addr}")

        try:
            connection.state = ConnectionState.CONNECTED

            # Send initial handshake
            handshake_request = JSONRPCRequest(
                method="mcp.handshake",
                params={
                    "protocol_version": "1.0",
                    "capabilities": [cap.to_dict() for cap in self.protocol_handler.capabilities],
                    "metadata": {
                        "server_name": self.name,
                        "server_version": self.version,
                        "connection_id": connection_id
                    }
                }
            )
            await connection.send(handshake_request.to_json())

            # Handle messages
            while True:
                data = await reader.readline()
                if not data:
                    break

                message = data.decode().strip()
                if not message:
                    continue

                try:
                    # Inject connection_id into params
                    msg_data = json.loads(message)
                    if isinstance(msg_data, dict) and "params" in msg_data:
                        if isinstance(msg_data["params"], dict):
                            msg_data["params"]["connection_id"] = connection_id
                        message = json.dumps(msg_data)

                    response = await self.protocol_handler.handle_message(message)
                    if response:
                        await connection.send(response)

                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON from {connection_id}: {e}")
                    error_response = JSONRPCResponse.error(
                        None,
                        ErrorCode.PARSE_ERROR.value,
                        str(e)
                    )
                    await connection.send(error_response.to_json())
                except Exception as e:
                    logger.error(f"Error handling message from {connection_id}: {e}")
                    error_response = JSONRPCResponse.error(
                        None,
                        ErrorCode.INTERNAL_ERROR.value,
                        str(e)
                    )
                    await connection.send(error_response.to_json())

        except Exception as e:
            logger.error(f"Error in TCP handler for {connection_id}: {e}")
        finally:
            await self._cleanup_connection(connection_id)

    async def _cleanup_connection(self, connection_id: str):
        """Clean up connection resources"""
        if connection_id in self.connections:
            connection = self.connections[connection_id]
            await connection.close()
            del self.connections[connection_id]

            # Clean up event streams
            keys_to_remove = [k for k in self.event_streams if k.startswith(f"{connection_id}:")]
            for key in keys_to_remove:
                del self.event_streams[key]

            logger.info(f"Cleaned up connection {connection_id}")

    async def start(self):
        """Start the MCP server"""
        if self.running:
            logger.warning("Server is already running")
            return

        self.running = True
        tasks = []

        # Start WebSocket server
        if self.websocket_port:
            self.websocket_server = await websockets.serve(
                self.handle_websocket_client,
                self.host,
                self.websocket_port
            )
            logger.info(f"MCP WebSocket server started on {self.host}:{self.websocket_port}")
            tasks.append(asyncio.create_task(self._keep_websocket_running()))

        # Start TCP server
        if self.tcp_port:
            self.tcp_server = await asyncio.start_server(
                self.handle_tcp_client,
                self.host,
                self.tcp_port
            )
            logger.info(f"MCP TCP server started on {self.host}:{self.tcp_port}")
            tasks.append(asyncio.create_task(self._keep_tcp_running()))

        # Start stream processor
        if self.enable_streaming:
            tasks.append(asyncio.create_task(self._process_streams()))

        # Wait for all tasks
        if tasks:
            await asyncio.gather(*tasks)

    async def _keep_websocket_running(self):
        """Keep WebSocket server running"""
        if self.websocket_server:
            await self.websocket_server.wait_closed()

    async def _keep_tcp_running(self):
        """Keep TCP server running"""
        if self.tcp_server:
            async with self.tcp_server:
                await self.tcp_server.serve_forever()

    async def _process_streams(self):
        """Process event streams"""
        while self.running:
            # Process each stream queue
            for stream_key, queue in list(self.event_streams.items()):
                try:
                    # Non-blocking get
                    while not queue.empty():
                        data = await queue.get()

                        # Parse connection_id and event_type from stream_key
                        parts = stream_key.split(":", 1)
                        if len(parts) == 2:
                            connection_id, event_type = parts

                            # Send stream data to client
                            notification = JSONRPCNotification(
                                method=f"stream.{event_type}",
                                params={"data": data, "stream_id": stream_key}
                            )

                            connection = self.connections.get(connection_id)
                            if connection:
                                await connection.send(notification.to_json())

                except Exception as e:
                    logger.error(f"Error processing stream {stream_key}: {e}")

            await asyncio.sleep(0.1)  # Small delay to prevent busy loop

    async def stop(self):
        """Stop the MCP server"""
        if not self.running:
            logger.warning("Server is not running")
            return

        self.running = False

        # Close all connections
        for connection_id in list(self.connections.keys()):
            await self._cleanup_connection(connection_id)

        # Stop servers
        if self.websocket_server:
            self.websocket_server.close()
            await self.websocket_server.wait_closed()

        if self.tcp_server:
            self.tcp_server.close()
            await self.tcp_server.wait_closed()

        logger.info("MCP server stopped")


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    async def main():
        # Create server
        server = MCPServer(
            name="nova-forge-mcp",
            websocket_port=8765,
            tcp_port=8766
        )

        # Add capabilities
        server.add_capability(MCPCapability(
            name="task_execution",
            version="1.0",
            methods=["task.create", "task.status", "task.complete"],
            description="Task execution capability"
        ))

        # Custom handler example
        async def handle_echo(**params):
            return {"echo": params.get("message", "")}

        server.register_handler("echo", handle_echo)

        # Start server
        try:
            await server.start()
        except KeyboardInterrupt:
            await server.stop()

    asyncio.run(main())