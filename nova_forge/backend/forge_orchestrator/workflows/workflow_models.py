"""
Nova Forge Workflow Data Models

Comprehensive data models for workflow definitions, execution state, tasks,
agents, and all workflow-related entities.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Union


class WorkflowStatus(Enum):
    """Workflow execution status"""
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class TaskType(Enum):
    """Types of tasks that can be executed"""
    BUILD = "build"
    TEST = "test"
    ANALYZE = "analyze"
    REVIEW = "review"
    DEPLOY = "deploy"
    MONITOR = "monitor"
    AUDIT = "audit"
    DOCUMENT = "document"
    CUSTOM = "custom"


class AgentType(Enum):
    """Types of agents in the system"""
    CODEX_CLI = "codex_cli"
    CLAUDE_CLI = "claude_cli"
    GEMINI_CLI = "gemini_cli"
    CURSOR = "cursor"
    AIDER = "aider"
    CUSTOM = "custom"


class ExecutionMode(Enum):
    """Workflow execution modes"""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    HYBRID = "hybrid"


class ConstraintType(Enum):
    """Types of scheduling constraints"""
    TIME_WINDOW = "time_window"
    RESOURCE_LIMIT = "resource_limit"
    DEPENDENCY = "dependency"
    AGENT_REQUIREMENT = "agent_requirement"
    CUSTOM = "custom"


@dataclass
class ResourceRequirement:
    """Resource requirement specification"""
    resource_type: str
    amount: int
    unit: str = "count"
    attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentCapability:
    """Agent capability definition"""
    name: str
    category: str
    confidence_score: float = 1.0
    resource_requirements: List[ResourceRequirement] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentInfo:
    """Agent information and metadata"""
    id: str
    name: str
    agent_type: AgentType
    capabilities: List[str]
    status: str = "available"
    endpoint: Optional[str] = None
    version: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskArtifact:
    """Task execution artifact"""
    name: str
    type: str
    uri: Optional[str] = None
    content: Optional[str] = None
    size_bytes: Optional[int] = None
    checksum: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentTask:
    """Task definition for agent execution"""
    id: str
    name: str
    description: str
    task_type: TaskType
    required_capabilities: List[str]
    resource_requirements: List[ResourceRequirement] = field(default_factory=list)
    estimated_duration_minutes: Optional[int] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)
    artifacts: List[TaskArtifact] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    """Result of task execution"""
    task_id: str
    agent_id: str
    success: bool
    result_data: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[TaskArtifact] = field(default_factory=list)
    execution_time_seconds: float = 0.0
    error_message: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchedulingConstraint:
    """Constraint for task scheduling"""
    type: ConstraintType
    parameters: Dict[str, Any] = field(default_factory=dict)
    description: Optional[str] = None


@dataclass
class ScheduledTask:
    """Task with scheduling information"""
    id: str
    task: AgentTask
    priority: float = 1.0
    deadline: Optional[datetime] = None
    constraints: List[SchedulingConstraint] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    state: str = "pending"
    allocated_resources: Dict[str, int] = field(default_factory=dict)


@dataclass
class ConditionalBranch:
    """Conditional execution branch"""
    condition: str
    tasks: List[AgentTask]
    description: Optional[str] = None


@dataclass
class ConditionGroup:
    """Group of conditional branches"""
    id: str
    condition: str
    branches: List[ConditionalBranch]
    default_branch: Optional[ConditionalBranch] = None


@dataclass
class WorkflowDefinition:
    """Complete workflow definition"""
    id: str
    name: str
    description: str
    version: str
    execution_mode: ExecutionMode
    tasks: List[AgentTask]
    condition_groups: List[ConditionGroup] = field(default_factory=list)
    global_constraints: List[SchedulingConstraint] = field(default_factory=list)
    timeout_minutes: Optional[int] = None
    retry_policy: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None


@dataclass
class WorkflowContext:
    """Execution context for workflow runs"""
    workflow_id: str
    execution_id: str
    user_id: Optional[str] = None
    project_id: Optional[str] = None
    environment: str = "development"
    metadata: Dict[str, Any] = field(default_factory=dict)
    start_time: datetime = field(default_factory=datetime.utcnow)


@dataclass
class WorkflowState:
    """Current state of workflow execution"""
    execution_id: str
    workflow_id: str
    status: WorkflowStatus = WorkflowStatus.CREATED
    current_step: Optional[str] = None
    completed_tasks: List[str] = field(default_factory=list)
    failed_tasks: List[str] = field(default_factory=list)
    active_tasks: List[str] = field(default_factory=list)
    results: Dict[str, TaskResult] = field(default_factory=dict)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    context: Optional[WorkflowContext] = None
    agents_available: List[AgentInfo] = field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowExecution:
    """Complete workflow execution record"""
    id: str
    workflow_id: str
    definition: Optional[WorkflowDefinition] = None
    context: Optional[WorkflowContext] = None
    workflow_state: Optional[WorkflowState] = None
    status: WorkflowStatus = WorkflowStatus.CREATED
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    result: Optional['ExecutionResult'] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    last_checkpoint_at: Optional[datetime] = None


@dataclass
class ExecutionResult:
    """Final result of workflow execution"""
    execution_id: str
    success: bool
    results: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[TaskArtifact] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    duration_seconds: float = 0.0
    tasks_completed: int = 0
    tasks_failed: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StateCheckpoint:
    """Workflow state checkpoint"""
    id: str
    execution_id: str
    data: Dict[str, Any]
    created_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StateTransition:
    """Workflow state transition record"""
    execution_id: str
    from_state: WorkflowStatus
    to_state: WorkflowStatus
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowMetrics:
    """Workflow execution metrics"""
    execution_id: str
    total_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    average_task_duration: float = 0.0
    total_duration: float = 0.0
    resource_utilization: Dict[str, float] = field(default_factory=dict)
    agent_performance: Dict[str, Dict[str, float]] = field(default_factory=dict)
    error_rate: float = 0.0
    throughput: float = 0.0
    collected_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class RetryPolicy:
    """Task retry policy configuration"""
    max_attempts: int = 3
    backoff_strategy: str = "exponential"
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 300.0
    retry_conditions: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowTemplate:
    """Reusable workflow template"""
    id: str
    name: str
    description: str
    version: str
    template_definition: WorkflowDefinition
    parameters: Dict[str, Any] = field(default_factory=dict)
    parameter_schema: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None


@dataclass
class WorkflowEvent:
    """Workflow event for observability"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    execution_id: str = ""
    event_type: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    data: Dict[str, Any] = field(default_factory=dict)
    source: str = "workflow_engine"
    severity: str = "info"


@dataclass
class AgentAssignment:
    """Agent assignment to task"""
    task_id: str
    agent_id: str
    assigned_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str = "assigned"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ResourceAllocation:
    """Resource allocation for workflow execution"""
    execution_id: str
    resource_type: str
    amount_allocated: int
    amount_used: int = 0
    allocated_at: datetime = field(default_factory=datetime.utcnow)
    released_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowDependency:
    """Dependency between workflows"""
    dependent_workflow_id: str
    dependency_workflow_id: str
    dependency_type: str = "completion"
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowHook:
    """Workflow execution hook"""
    id: str
    name: str
    trigger_event: str
    action: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


@dataclass
class WorkflowApproval:
    """Workflow approval requirement"""
    id: str
    execution_id: str
    step_id: str
    required_approvers: List[str]
    approved_by: List[str] = field(default_factory=list)
    approval_message: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    approved_at: Optional[datetime] = None
    status: str = "pending"


# Factory functions for creating common workflow patterns

def create_sequential_workflow(
    name: str,
    tasks: List[AgentTask],
    description: str = ""
) -> WorkflowDefinition:
    """Create a sequential workflow definition"""
    return WorkflowDefinition(
        id=str(uuid.uuid4()),
        name=name,
        description=description,
        version="1.0",
        execution_mode=ExecutionMode.SEQUENTIAL,
        tasks=tasks
    )


def create_parallel_workflow(
    name: str,
    tasks: List[AgentTask],
    description: str = ""
) -> WorkflowDefinition:
    """Create a parallel workflow definition"""
    return WorkflowDefinition(
        id=str(uuid.uuid4()),
        name=name,
        description=description,
        version="1.0",
        execution_mode=ExecutionMode.PARALLEL,
        tasks=tasks
    )


def create_conditional_workflow(
    name: str,
    condition_groups: List[ConditionGroup],
    description: str = ""
) -> WorkflowDefinition:
    """Create a conditional workflow definition"""
    # Extract all tasks from condition groups
    all_tasks = []
    for group in condition_groups:
        for branch in group.branches:
            all_tasks.extend(branch.tasks)
        if group.default_branch:
            all_tasks.extend(group.default_branch.tasks)

    return WorkflowDefinition(
        id=str(uuid.uuid4()),
        name=name,
        description=description,
        version="1.0",
        execution_mode=ExecutionMode.CONDITIONAL,
        tasks=all_tasks,
        condition_groups=condition_groups
    )


def create_build_task(
    name: str,
    target: str,
    capabilities: List[str] = None
) -> AgentTask:
    """Create a build task"""
    return AgentTask(
        id=str(uuid.uuid4()),
        name=name,
        description=f"Build {target}",
        task_type=TaskType.BUILD,
        required_capabilities=capabilities or ["build"],
        parameters={"target": target},
        estimated_duration_minutes=30
    )


def create_test_task(
    name: str,
    test_suite: str,
    capabilities: List[str] = None
) -> AgentTask:
    """Create a test task"""
    return AgentTask(
        id=str(uuid.uuid4()),
        name=name,
        description=f"Run tests for {test_suite}",
        task_type=TaskType.TEST,
        required_capabilities=capabilities or ["test"],
        parameters={"test_suite": test_suite},
        estimated_duration_minutes=15
    )


def create_analysis_task(
    name: str,
    analysis_type: str,
    capabilities: List[str] = None
) -> AgentTask:
    """Create an analysis task"""
    return AgentTask(
        id=str(uuid.uuid4()),
        name=name,
        description=f"Perform {analysis_type} analysis",
        task_type=TaskType.ANALYZE,
        required_capabilities=capabilities or ["analyze"],
        parameters={"analysis_type": analysis_type},
        estimated_duration_minutes=20
    )


def create_review_task(
    name: str,
    review_target: str,
    capabilities: List[str] = None
) -> AgentTask:
    """Create a review task"""
    return AgentTask(
        id=str(uuid.uuid4()),
        name=name,
        description=f"Review {review_target}",
        task_type=TaskType.REVIEW,
        required_capabilities=capabilities or ["review"],
        parameters={"review_target": review_target},
        estimated_duration_minutes=25
    )


# Validation functions

def validate_workflow_definition(definition: WorkflowDefinition) -> List[str]:
    """Validate workflow definition and return list of errors"""
    errors = []

    if not definition.id:
        errors.append("Workflow ID is required")

    if not definition.name:
        errors.append("Workflow name is required")

    if not definition.tasks:
        errors.append("At least one task is required")

    # Check task dependencies
    task_ids = {task.id for task in definition.tasks}
    for task in definition.tasks:
        for dep_id in task.dependencies:
            if dep_id not in task_ids:
                errors.append(f"Task {task.id} depends on non-existent task {dep_id}")

    # Check for circular dependencies
    if _has_circular_dependencies(definition.tasks):
        errors.append("Circular dependencies detected in workflow")

    return errors


def _has_circular_dependencies(tasks: List[AgentTask]) -> bool:
    """Check for circular dependencies in tasks"""
    # Simple cycle detection using DFS
    task_deps = {task.id: task.dependencies for task in tasks}
    visited = set()
    rec_stack = set()

    def dfs(task_id: str) -> bool:
        if task_id in rec_stack:
            return True
        if task_id in visited:
            return False

        visited.add(task_id)
        rec_stack.add(task_id)

        for dep in task_deps.get(task_id, []):
            if dfs(dep):
                return True

        rec_stack.remove(task_id)
        return False

    for task in tasks:
        if task.id not in visited:
            if dfs(task.id):
                return True

    return False


# Utility functions

def get_workflow_duration_estimate(definition: WorkflowDefinition) -> int:
    """Estimate workflow duration in minutes"""
    if definition.execution_mode == ExecutionMode.SEQUENTIAL:
        return sum(task.estimated_duration_minutes or 30 for task in definition.tasks)
    elif definition.execution_mode == ExecutionMode.PARALLEL:
        return max(task.estimated_duration_minutes or 30 for task in definition.tasks)
    else:
        # Conservative estimate for conditional/hybrid
        return sum(task.estimated_duration_minutes or 30 for task in definition.tasks) // 2


def get_required_capabilities(definition: WorkflowDefinition) -> Set[str]:
    """Get all required capabilities for a workflow"""
    capabilities = set()
    for task in definition.tasks:
        capabilities.update(task.required_capabilities)
    return capabilities


def serialize_workflow_state(state: WorkflowState) -> Dict[str, Any]:
    """Serialize workflow state to dictionary"""
    return {
        "execution_id": state.execution_id,
        "workflow_id": state.workflow_id,
        "status": state.status.value,
        "current_step": state.current_step,
        "completed_tasks": state.completed_tasks,
        "failed_tasks": state.failed_tasks,
        "active_tasks": state.active_tasks,
        "results": {k: v.__dict__ for k, v in state.results.items()},
        "errors": state.errors,
        "started_at": state.started_at.isoformat() if state.started_at else None,
        "completed_at": state.completed_at.isoformat() if state.completed_at else None,
        "metadata": state.metadata
    }


def deserialize_workflow_state(data: Dict[str, Any]) -> WorkflowState:
    """Deserialize workflow state from dictionary"""
    # Simplified deserialization - would need more robust implementation
    state = WorkflowState(
        execution_id=data["execution_id"],
        workflow_id=data["workflow_id"],
        status=WorkflowStatus(data["status"]),
        current_step=data.get("current_step"),
        completed_tasks=data.get("completed_tasks", []),
        failed_tasks=data.get("failed_tasks", []),
        active_tasks=data.get("active_tasks", []),
        errors=data.get("errors", []),
        metadata=data.get("metadata", {})
    )

    if data.get("started_at"):
        state.started_at = datetime.fromisoformat(data["started_at"])
    if data.get("completed_at"):
        state.completed_at = datetime.fromisoformat(data["completed_at"])

    return state