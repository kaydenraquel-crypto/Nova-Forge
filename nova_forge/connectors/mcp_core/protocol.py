"""
MCP Protocol Implementation - JSON-RPC 2.0 Compliant
Follows Anthropic's Model Context Protocol specifications
"""

import json
import uuid
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
import asyncio
from datetime import datetime


class JSONRPCError(Exception):
    """Base exception for JSON-RPC errors"""

    def __init__(self, code: int, message: str, data: Optional[Any] = None):
        self.code = code
        self.message = message
        self.data = data
        super().__init__(f"JSON-RPC Error {code}: {message}")


class ErrorCode(Enum):
    """Standard JSON-RPC 2.0 error codes"""
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603

    # MCP-specific error codes (custom range)
    CAPABILITY_NOT_SUPPORTED = -32001
    RESOURCE_NOT_FOUND = -32002
    PERMISSION_DENIED = -32003
    RATE_LIMITED = -32004
    TIMEOUT = -32005


@dataclass
class JSONRPCRequest:
    """JSON-RPC 2.0 Request"""
    method: str
    params: Optional[Union[Dict[str, Any], List[Any]]] = None
    id: Optional[Union[str, int]] = field(default_factory=lambda: str(uuid.uuid4()))
    jsonrpc: str = "2.0"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        data = {
            "jsonrpc": self.jsonrpc,
            "method": self.method,
            "id": self.id
        }
        if self.params is not None:
            data["params"] = self.params
        return data

    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JSONRPCRequest":
        """Create from dictionary"""
        if "jsonrpc" not in data or data["jsonrpc"] != "2.0":
            raise JSONRPCError(
                ErrorCode.INVALID_REQUEST.value,
                "Invalid JSON-RPC version"
            )
        if "method" not in data:
            raise JSONRPCError(
                ErrorCode.INVALID_REQUEST.value,
                "Missing method field"
            )

        return cls(
            method=data["method"],
            params=data.get("params"),
            id=data.get("id"),
            jsonrpc=data["jsonrpc"]
        )


@dataclass
class JSONRPCResponse:
    """JSON-RPC 2.0 Response"""
    id: Optional[Union[str, int]]
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None
    jsonrpc: str = "2.0"

    def __post_init__(self):
        """Validate response has either result or error, but not both"""
        if (self.result is None and self.error is None) or \
           (self.result is not None and self.error is not None):
            raise ValueError("Response must have either result or error, not both")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        data = {
            "jsonrpc": self.jsonrpc,
            "id": self.id
        }
        if self.result is not None:
            data["result"] = self.result
        elif self.error is not None:
            data["error"] = self.error
        return data

    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JSONRPCResponse":
        """Create from dictionary"""
        if "jsonrpc" not in data or data["jsonrpc"] != "2.0":
            raise JSONRPCError(
                ErrorCode.INVALID_REQUEST.value,
                "Invalid JSON-RPC version"
            )

        return cls(
            id=data.get("id"),
            result=data.get("result"),
            error=data.get("error"),
            jsonrpc=data["jsonrpc"]
        )

    @classmethod
    def success(cls, id: Optional[Union[str, int]], result: Any) -> "JSONRPCResponse":
        """Create a success response"""
        return cls(id=id, result=result)

    @classmethod
    def error(cls, id: Optional[Union[str, int]],
              code: int, message: str,
              data: Optional[Any] = None) -> "JSONRPCResponse":
        """Create an error response"""
        error_dict = {
            "code": code,
            "message": message
        }
        if data is not None:
            error_dict["data"] = data
        return cls(id=id, error=error_dict)


@dataclass
class JSONRPCNotification:
    """JSON-RPC 2.0 Notification (request without id)"""
    method: str
    params: Optional[Union[Dict[str, Any], List[Any]]] = None
    jsonrpc: str = "2.0"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        data = {
            "jsonrpc": self.jsonrpc,
            "method": self.method
        }
        if self.params is not None:
            data["params"] = self.params
        return data

    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict())


class JSONRPCBatch:
    """Handle batch requests/responses"""

    def __init__(self):
        self.items: List[Union[JSONRPCRequest, JSONRPCNotification]] = []

    def add_request(self, request: JSONRPCRequest):
        """Add a request to the batch"""
        self.items.append(request)

    def add_notification(self, notification: JSONRPCNotification):
        """Add a notification to the batch"""
        self.items.append(notification)

    def to_json(self) -> str:
        """Convert batch to JSON string"""
        return json.dumps([item.to_dict() for item in self.items])

    @classmethod
    def from_json(cls, json_str: str) -> "JSONRPCBatch":
        """Parse batch from JSON string"""
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise JSONRPCError(
                ErrorCode.PARSE_ERROR.value,
                f"Invalid JSON: {str(e)}"
            )

        if not isinstance(data, list) or len(data) == 0:
            raise JSONRPCError(
                ErrorCode.INVALID_REQUEST.value,
                "Batch must be a non-empty array"
            )

        batch = cls()
        for item in data:
            if "id" in item:
                batch.items.append(JSONRPCRequest.from_dict(item))
            else:
                batch.items.append(JSONRPCNotification(
                    method=item["method"],
                    params=item.get("params")
                ))
        return batch


class MessageHandler:
    """Base class for handling JSON-RPC messages"""

    def __init__(self):
        self.methods: Dict[str, callable] = {}
        self._pending_requests: Dict[str, asyncio.Future] = {}

    def register_method(self, name: str, handler: callable):
        """Register a method handler"""
        self.methods[name] = handler

    async def handle_request(self, request: JSONRPCRequest) -> Optional[JSONRPCResponse]:
        """Handle a single request"""
        if request.method not in self.methods:
            if request.id is not None:
                return JSONRPCResponse.error(
                    request.id,
                    ErrorCode.METHOD_NOT_FOUND.value,
                    f"Method '{request.method}' not found"
                )
            return None  # Notifications don't get responses

        try:
            handler = self.methods[request.method]

            # Call handler with params
            if asyncio.iscoroutinefunction(handler):
                if request.params is None:
                    result = await handler()
                elif isinstance(request.params, dict):
                    result = await handler(**request.params)
                elif isinstance(request.params, list):
                    result = await handler(*request.params)
                else:
                    result = await handler(request.params)
            else:
                if request.params is None:
                    result = handler()
                elif isinstance(request.params, dict):
                    result = handler(**request.params)
                elif isinstance(request.params, list):
                    result = handler(*request.params)
                else:
                    result = handler(request.params)

            # Return response only if it's not a notification
            if request.id is not None:
                return JSONRPCResponse.success(request.id, result)
            return None

        except TypeError as e:
            if request.id is not None:
                return JSONRPCResponse.error(
                    request.id,
                    ErrorCode.INVALID_PARAMS.value,
                    f"Invalid parameters: {str(e)}"
                )
            return None
        except Exception as e:
            if request.id is not None:
                return JSONRPCResponse.error(
                    request.id,
                    ErrorCode.INTERNAL_ERROR.value,
                    f"Internal error: {str(e)}"
                )
            return None

    async def handle_notification(self, notification: JSONRPCNotification):
        """Handle a notification (no response expected)"""
        if notification.method in self.methods:
            try:
                handler = self.methods[notification.method]
                if asyncio.iscoroutinefunction(handler):
                    if notification.params is None:
                        await handler()
                    elif isinstance(notification.params, dict):
                        await handler(**notification.params)
                    elif isinstance(notification.params, list):
                        await handler(*notification.params)
                    else:
                        await handler(notification.params)
                else:
                    if notification.params is None:
                        handler()
                    elif isinstance(notification.params, dict):
                        handler(**notification.params)
                    elif isinstance(notification.params, list):
                        handler(*notification.params)
                    else:
                        handler(notification.params)
            except Exception:
                # Notifications don't return errors
                pass

    async def handle_message(self, message: str) -> Optional[str]:
        """Handle incoming JSON-RPC message"""
        try:
            data = json.loads(message)
        except json.JSONDecodeError as e:
            error_response = JSONRPCResponse.error(
                None,
                ErrorCode.PARSE_ERROR.value,
                f"Parse error: {str(e)}"
            )
            return error_response.to_json()

        # Handle batch requests
        if isinstance(data, list):
            if len(data) == 0:
                error_response = JSONRPCResponse.error(
                    None,
                    ErrorCode.INVALID_REQUEST.value,
                    "Batch cannot be empty"
                )
                return error_response.to_json()

            responses = []
            for item in data:
                try:
                    if "id" in item:
                        request = JSONRPCRequest.from_dict(item)
                        response = await self.handle_request(request)
                        if response:
                            responses.append(response.to_dict())
                    else:
                        notification = JSONRPCNotification(
                            method=item.get("method"),
                            params=item.get("params")
                        )
                        await self.handle_notification(notification)
                except Exception as e:
                    if "id" in item:
                        error_response = JSONRPCResponse.error(
                            item.get("id"),
                            ErrorCode.INTERNAL_ERROR.value,
                            str(e)
                        )
                        responses.append(error_response.to_dict())

            if responses:
                return json.dumps(responses)
            return None

        # Handle single request/notification
        try:
            if "id" in data:
                request = JSONRPCRequest.from_dict(data)
                response = await self.handle_request(request)
                if response:
                    return response.to_json()
            else:
                notification = JSONRPCNotification(
                    method=data.get("method"),
                    params=data.get("params")
                )
                await self.handle_notification(notification)
            return None
        except JSONRPCError as e:
            error_response = JSONRPCResponse.error(
                data.get("id"),
                e.code,
                e.message,
                e.data
            )
            return error_response.to_json()
        except Exception as e:
            error_response = JSONRPCResponse.error(
                data.get("id"),
                ErrorCode.INTERNAL_ERROR.value,
                str(e)
            )
            return error_response.to_json()


# MCP-specific protocol extensions
@dataclass
class MCPCapability:
    """MCP Capability descriptor"""
    name: str
    version: str
    methods: List[str]
    description: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MCPHandshake:
    """MCP Handshake message"""
    protocol_version: str = "1.0"
    capabilities: List[MCPCapability] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "capabilities": [cap.to_dict() for cap in self.capabilities],
            "metadata": self.metadata
        }


class MCPProtocolHandler(MessageHandler):
    """MCP-specific protocol handler extending JSON-RPC"""

    def __init__(self, agent_name: str, agent_version: str = "1.0"):
        super().__init__()
        self.agent_name = agent_name
        self.agent_version = agent_version
        self.capabilities: List[MCPCapability] = []
        self.connected_peers: Dict[str, MCPHandshake] = {}

        # Register MCP-specific methods
        self.register_method("mcp.handshake", self._handle_handshake)
        self.register_method("mcp.ping", self._handle_ping)
        self.register_method("mcp.capabilities", self._handle_capabilities)
        self.register_method("mcp.disconnect", self._handle_disconnect)

    def add_capability(self, capability: MCPCapability):
        """Add a capability to this handler"""
        self.capabilities.append(capability)

        # Register methods for this capability
        for method in capability.methods:
            if method not in self.methods:
                # Create a placeholder that will be overridden by specific implementations
                self.register_method(method, self._capability_not_implemented)

    async def _capability_not_implemented(self, **kwargs):
        """Default handler for unimplemented capability methods"""
        raise JSONRPCError(
            ErrorCode.CAPABILITY_NOT_SUPPORTED.value,
            "Capability method not implemented"
        )

    async def _handle_handshake(self, **params) -> Dict[str, Any]:
        """Handle MCP handshake"""
        peer_handshake = MCPHandshake(
            protocol_version=params.get("protocol_version", "1.0"),
            capabilities=[
                MCPCapability(**cap) for cap in params.get("capabilities", [])
            ],
            metadata=params.get("metadata", {})
        )

        peer_id = params.get("agent_name", str(uuid.uuid4()))
        self.connected_peers[peer_id] = peer_handshake

        # Return our handshake
        return MCPHandshake(
            protocol_version="1.0",
            capabilities=self.capabilities,
            metadata={
                "agent_name": self.agent_name,
                "agent_version": self.agent_version,
                "timestamp": datetime.utcnow().isoformat()
            }
        ).to_dict()

    async def _handle_ping(self, **params) -> Dict[str, Any]:
        """Handle ping request"""
        return {
            "pong": True,
            "timestamp": datetime.utcnow().isoformat(),
            "agent_name": self.agent_name
        }

    async def _handle_capabilities(self, **params) -> Dict[str, Any]:
        """Return current capabilities"""
        return {
            "capabilities": [cap.to_dict() for cap in self.capabilities]
        }

    async def _handle_disconnect(self, **params) -> Dict[str, Any]:
        """Handle disconnect request"""
        peer_id = params.get("agent_name")
        if peer_id and peer_id in self.connected_peers:
            del self.connected_peers[peer_id]

        return {
            "disconnected": True,
            "timestamp": datetime.utcnow().isoformat()
        }