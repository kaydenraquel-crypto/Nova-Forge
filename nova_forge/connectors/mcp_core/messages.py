"""
MCP Message Definitions
Standard message types and schemas for MCP protocol
"""

from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
import uuid


class MessageType(Enum):
    """MCP message types"""
    # Core protocol messages
    HANDSHAKE = "mcp.handshake"
    PING = "mcp.ping"
    PONG = "mcp.pong"
    CAPABILITIES = "mcp.capabilities"
    DISCONNECT = "mcp.disconnect"

    # Generic message types for connectors
    REQUEST = "request"
    RESPONSE = "response"
    ERROR = "error"

    # Authentication
    AUTHENTICATE = "authenticate"
    AUTH_RESPONSE = "auth.response"

    # Subscription
    SUBSCRIBE = "subscribe"
    UNSUBSCRIBE = "unsubscribe"

    # Streaming
    STREAM_START = "stream.start"
    STREAM_DATA = "stream.data"
    STREAM_END = "stream.end"
    STREAM = "stream.data"  # Alias for compatibility

    # Task management (example domain)
    TASK_CREATE = "task.create"
    TASK_UPDATE = "task.update"
    TASK_STATUS = "task.status"
    TASK_COMPLETE = "task.complete"
    TASK_CANCEL = "task.cancel"

    # Agent management
    AGENT_REGISTER = "agent.register"
    AGENT_UNREGISTER = "agent.unregister"
    AGENT_STATUS = "agent.status"
    AGENT_HEARTBEAT = "agent.heartbeat"

    # Workspace management
    WORKSPACE_CREATE = "workspace.create"
    WORKSPACE_LOCK = "workspace.lock"
    WORKSPACE_UNLOCK = "workspace.unlock"
    WORKSPACE_DELETE = "workspace.delete"


class TaskStatus(Enum):
    """Task status enum"""
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentStatus(Enum):
    """Agent status enum"""
    OFFLINE = "offline"
    ONLINE = "online"
    BUSY = "busy"
    IDLE = "idle"
    ERROR = "error"


@dataclass
class MCPMessage:
    """Base class for MCP messages"""
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        data = asdict(self)
        # Convert datetime to ISO format
        if isinstance(data.get("timestamp"), datetime):
            data["timestamp"] = data["timestamp"].isoformat()
        return data


@dataclass
class AuthenticationRequest(MCPMessage):
    """Authentication request message"""
    method: str = "basic"  # basic, oauth, token, etc.
    credentials: Dict[str, Any] = field(default_factory=dict)
    client_id: Optional[str] = None
    client_name: Optional[str] = None


@dataclass
class AuthenticationResponse(MCPMessage):
    """Authentication response message"""
    authenticated: bool = False
    token: Optional[str] = None
    expires_at: Optional[datetime] = None
    permissions: List[str] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class TaskMessage(MCPMessage):
    """Base class for task-related messages"""
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_type: str = "generic"
    status: TaskStatus = TaskStatus.PENDING
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskCreateRequest(TaskMessage):
    """Task creation request"""
    name: str = ""
    description: str = ""
    priority: int = 0
    dependencies: List[str] = field(default_factory=list)
    requirements: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[float] = None
    retry_count: int = 0


@dataclass
class TaskUpdateRequest(TaskMessage):
    """Task update request"""
    updates: Dict[str, Any] = field(default_factory=dict)
    partial: bool = True  # If true, only update specified fields


@dataclass
class TaskStatusResponse(TaskMessage):
    """Task status response"""
    progress: float = 0.0  # 0.0 to 1.0
    message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    result: Optional[Any] = None


@dataclass
class AgentMessage(MCPMessage):
    """Base class for agent-related messages"""
    agent_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_name: str = ""
    agent_type: str = "generic"
    status: AgentStatus = AgentStatus.OFFLINE
    capabilities: List[str] = field(default_factory=list)


@dataclass
class AgentRegisterRequest(AgentMessage):
    """Agent registration request"""
    version: str = "1.0"
    max_concurrent_tasks: int = 1
    supported_task_types: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentStatusUpdate(AgentMessage):
    """Agent status update"""
    current_tasks: List[str] = field(default_factory=list)
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    last_heartbeat: datetime = field(default_factory=datetime.utcnow)


@dataclass
class WorkspaceMessage(MCPMessage):
    """Base class for workspace-related messages"""
    workspace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    workspace_type: str = "generic"
    path: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkspaceCreateRequest(WorkspaceMessage):
    """Workspace creation request"""
    name: str = ""
    template: Optional[str] = None
    git_url: Optional[str] = None
    branch: Optional[str] = None
    ephemeral: bool = False
    auto_cleanup: bool = True


@dataclass
class WorkspaceLockRequest(WorkspaceMessage):
    """Workspace lock request"""
    lock_type: str = "exclusive"  # exclusive, shared, read, write
    agent_id: str = ""
    duration: Optional[float] = None  # Lock duration in seconds
    reason: Optional[str] = None


@dataclass
class StreamMessage(MCPMessage):
    """Base class for stream messages"""
    stream_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    stream_type: str = "data"
    sequence: int = 0
    final: bool = False


@dataclass
class StreamDataMessage(StreamMessage):
    """Stream data message"""
    data: Any = None
    encoding: str = "json"  # json, binary, text
    compressed: bool = False
    checksum: Optional[str] = None


@dataclass
class EventMessage(MCPMessage):
    """Generic event message"""
    event_type: str = ""
    source: str = ""
    target: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ErrorMessage(MCPMessage):
    """Error message"""
    error_code: int = 0
    error_message: str = ""
    error_details: Optional[Dict[str, Any]] = None
    recoverable: bool = True
    retry_after: Optional[float] = None


@dataclass
class MetricsMessage(MCPMessage):
    """Metrics/telemetry message"""
    metric_type: str = ""
    metric_name: str = ""
    value: Union[int, float, Dict[str, Any]] = 0
    unit: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)
    aggregation: str = "last"  # last, sum, avg, min, max


@dataclass
class LogMessage(MCPMessage):
    """Log message"""
    level: str = "info"  # debug, info, warning, error, critical
    logger: str = ""
    message: str = ""
    context: Dict[str, Any] = field(default_factory=dict)
    traceback: Optional[str] = None


# Message schemas for validation
MESSAGE_SCHEMAS = {
    MessageType.HANDSHAKE: {
        "type": "object",
        "required": ["protocol_version"],
        "properties": {
            "protocol_version": {"type": "string"},
            "capabilities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["name", "version", "methods"],
                    "properties": {
                        "name": {"type": "string"},
                        "version": {"type": "string"},
                        "methods": {"type": "array", "items": {"type": "string"}},
                        "description": {"type": "string"}
                    }
                }
            },
            "metadata": {"type": "object"}
        }
    },
    MessageType.TASK_CREATE: {
        "type": "object",
        "required": ["name", "task_type"],
        "properties": {
            "task_id": {"type": "string"},
            "name": {"type": "string"},
            "description": {"type": "string"},
            "task_type": {"type": "string"},
            "priority": {"type": "integer", "minimum": 0, "maximum": 10},
            "dependencies": {"type": "array", "items": {"type": "string"}},
            "requirements": {"type": "object"},
            "timeout": {"type": "number", "minimum": 0},
            "retry_count": {"type": "integer", "minimum": 0}
        }
    },
    MessageType.AGENT_REGISTER: {
        "type": "object",
        "required": ["agent_name", "agent_type"],
        "properties": {
            "agent_id": {"type": "string"},
            "agent_name": {"type": "string"},
            "agent_type": {"type": "string"},
            "version": {"type": "string"},
            "capabilities": {"type": "array", "items": {"type": "string"}},
            "max_concurrent_tasks": {"type": "integer", "minimum": 1},
            "supported_task_types": {"type": "array", "items": {"type": "string"}},
            "metadata": {"type": "object"}
        }
    },
    MessageType.WORKSPACE_CREATE: {
        "type": "object",
        "required": ["name", "workspace_type"],
        "properties": {
            "workspace_id": {"type": "string"},
            "name": {"type": "string"},
            "workspace_type": {"type": "string"},
            "path": {"type": "string"},
            "template": {"type": "string"},
            "git_url": {"type": "string"},
            "branch": {"type": "string"},
            "ephemeral": {"type": "boolean"},
            "auto_cleanup": {"type": "boolean"},
            "metadata": {"type": "object"}
        }
    },
    MessageType.STREAM_DATA: {
        "type": "object",
        "required": ["stream_id", "data"],
        "properties": {
            "stream_id": {"type": "string"},
            "sequence": {"type": "integer", "minimum": 0},
            "data": {},  # Any type
            "encoding": {"type": "string", "enum": ["json", "binary", "text"]},
            "compressed": {"type": "boolean"},
            "checksum": {"type": "string"},
            "final": {"type": "boolean"}
        }
    }
}


def create_task_create_message(
    name: str,
    task_type: str = "generic",
    description: str = "",
    priority: int = 0,
    **kwargs
) -> TaskCreateRequest:
    """Helper to create a task creation message"""
    return TaskCreateRequest(
        name=name,
        task_type=task_type,
        description=description,
        priority=priority,
        **kwargs
    )


def create_agent_register_message(
    agent_name: str,
    agent_type: str,
    capabilities: List[str],
    **kwargs
) -> AgentRegisterRequest:
    """Helper to create an agent registration message"""
    return AgentRegisterRequest(
        agent_name=agent_name,
        agent_type=agent_type,
        capabilities=capabilities,
        **kwargs
    )


def create_error_message(
    error_code: int,
    error_message: str,
    recoverable: bool = True,
    **kwargs
) -> ErrorMessage:
    """Helper to create an error message"""
    return ErrorMessage(
        error_code=error_code,
        error_message=error_message,
        recoverable=recoverable,
        **kwargs
    )