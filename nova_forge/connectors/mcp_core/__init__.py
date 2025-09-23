"""
MCP Core - Model Context Protocol Implementation
Provides JSON-RPC 2.0 compliant protocol with bidirectional streaming
"""

from .protocol import (
    JSONRPCError,
    ErrorCode,
    JSONRPCRequest,
    JSONRPCResponse,
    JSONRPCNotification,
    JSONRPCBatch,
    MessageHandler,
    MCPCapability,
    MCPHandshake,
    MCPProtocolHandler
)

from .server import (
    ConnectionState,
    ClientConnection,
    MCPServer
)

from .client import (
    ClientState,
    PendingRequest,
    MCPClient
)

from .messages import (
    MessageType,
    TaskStatus,
    AgentStatus,
    MCPMessage,
    AuthenticationRequest,
    AuthenticationResponse,
    TaskMessage,
    TaskCreateRequest,
    TaskUpdateRequest,
    TaskStatusResponse,
    AgentMessage,
    AgentRegisterRequest,
    AgentStatusUpdate,
    WorkspaceMessage,
    WorkspaceCreateRequest,
    WorkspaceLockRequest,
    StreamMessage,
    StreamDataMessage,
    EventMessage,
    ErrorMessage,
    MetricsMessage,
    LogMessage,
    MESSAGE_SCHEMAS,
    create_task_create_message,
    create_agent_register_message,
    create_error_message
)

from .validation import (
    ValidationError,
    ValidationRule,
    ValidationResult,
    Validator,
    TypeValidator,
    RangeValidator,
    LengthValidator,
    PatternValidator,
    EnumValidator,
    RequiredFieldsValidator,
    SchemaValidator,
    MessageValidator,
    default_validator,
    validate_json_rpc_request,
    validate_json_rpc_response,
    validate_mcp_capability,
    validate_timestamp,
    validate_uuid
)

__version__ = "1.0.0"
__author__ = "Nova Forge Team"

__all__ = [
    # Protocol
    "JSONRPCError",
    "ErrorCode",
    "JSONRPCRequest",
    "JSONRPCResponse",
    "JSONRPCNotification",
    "JSONRPCBatch",
    "MessageHandler",
    "MCPCapability",
    "MCPHandshake",
    "MCPProtocolHandler",

    # Server
    "ConnectionState",
    "ClientConnection",
    "MCPServer",

    # Client
    "ClientState",
    "PendingRequest",
    "MCPClient",

    # Messages
    "MessageType",
    "TaskStatus",
    "AgentStatus",
    "MCPMessage",
    "AuthenticationRequest",
    "AuthenticationResponse",
    "TaskMessage",
    "TaskCreateRequest",
    "TaskUpdateRequest",
    "TaskStatusResponse",
    "AgentMessage",
    "AgentRegisterRequest",
    "AgentStatusUpdate",
    "WorkspaceMessage",
    "WorkspaceCreateRequest",
    "WorkspaceLockRequest",
    "StreamMessage",
    "StreamDataMessage",
    "EventMessage",
    "ErrorMessage",
    "MetricsMessage",
    "LogMessage",
    "MESSAGE_SCHEMAS",
    "create_task_create_message",
    "create_agent_register_message",
    "create_error_message",

    # Validation
    "ValidationError",
    "ValidationRule",
    "ValidationResult",
    "Validator",
    "TypeValidator",
    "RangeValidator",
    "LengthValidator",
    "PatternValidator",
    "EnumValidator",
    "RequiredFieldsValidator",
    "SchemaValidator",
    "MessageValidator",
    "default_validator",
    "validate_json_rpc_request",
    "validate_json_rpc_response",
    "validate_mcp_capability",
    "validate_timestamp",
    "validate_uuid",
]