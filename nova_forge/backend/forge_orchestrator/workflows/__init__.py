"""
Nova Forge Multi-Agent Workflow Engine

This package provides a comprehensive workflow orchestration system for coordinating
multiple AI agents in complex, distributed workflows.

Key Components:
- WorkflowEngine: Core orchestration engine
- AgentCoordinator: Agent assignment and management
- TaskScheduler: Intelligent task scheduling
- WorkflowStateManager: State persistence and recovery
- Execution Patterns: Parallel, sequential, conditional, and retry patterns
"""

from .engine import WorkflowEngine, ExecutionMode, ExecutionConfig
from .coordinator import AgentCoordinator, AgentStatus, TaskPriority
from .scheduler import TaskScheduler, SchedulingPolicy
from .state_manager import WorkflowStateManager, StateStorageBackend
from .workflow_models import (
    # Core models
    WorkflowDefinition,
    WorkflowExecution,
    WorkflowState,
    WorkflowStatus,
    AgentTask,
    TaskResult,
    ExecutionResult,

    # Agent models
    AgentInfo,
    AgentType,
    AgentCapability,

    # Task models
    TaskType,
    TaskArtifact,
    ScheduledTask,

    # Workflow patterns
    ConditionalBranch,
    ConditionGroup,

    # Utility models
    WorkflowContext,
    RetryPolicy,
    WorkflowMetrics,

    # Factory functions
    create_sequential_workflow,
    create_parallel_workflow,
    create_conditional_workflow,
    create_build_task,
    create_test_task,
    create_analysis_task,
    create_review_task,

    # Validation
    validate_workflow_definition
)

# Import execution patterns
from .patterns import (
    # Parallel execution
    ParallelExecutionEngine,
    ParallelExecutionConfig,
    execute_parallel_tasks_simple,

    # Sequential execution
    SequentialExecutionEngine,
    SequentialExecutionConfig,
    execute_linear_workflow,

    # Conditional execution
    ConditionalExecutionEngine,
    ConditionalExecutionConfig,
    create_simple_condition_group,
    create_multi_branch_condition_group,

    # Retry patterns
    RetryEngine,
    RetryStrategy,
    create_retry_policy,
    create_aggressive_retry_policy,
    create_conservative_retry_policy
)

__version__ = "1.0.0"

__all__ = [
    # Core engine components
    "WorkflowEngine",
    "AgentCoordinator",
    "TaskScheduler",
    "WorkflowStateManager",

    # Configuration classes
    "ExecutionConfig",
    "ParallelExecutionConfig",
    "SequentialExecutionConfig",
    "ConditionalExecutionConfig",

    # Enums
    "ExecutionMode",
    "WorkflowStatus",
    "AgentStatus",
    "AgentType",
    "TaskType",
    "TaskPriority",
    "SchedulingPolicy",
    "StateStorageBackend",
    "RetryStrategy",

    # Core data models
    "WorkflowDefinition",
    "WorkflowExecution",
    "WorkflowState",
    "WorkflowContext",
    "AgentTask",
    "TaskResult",
    "ExecutionResult",
    "AgentInfo",
    "AgentCapability",
    "TaskArtifact",
    "ScheduledTask",
    "ConditionalBranch",
    "ConditionGroup",
    "RetryPolicy",
    "WorkflowMetrics",

    # Execution pattern engines
    "ParallelExecutionEngine",
    "SequentialExecutionEngine",
    "ConditionalExecutionEngine",
    "RetryEngine",

    # Factory functions
    "create_sequential_workflow",
    "create_parallel_workflow",
    "create_conditional_workflow",
    "create_build_task",
    "create_test_task",
    "create_analysis_task",
    "create_review_task",
    "create_simple_condition_group",
    "create_multi_branch_condition_group",
    "create_retry_policy",
    "create_aggressive_retry_policy",
    "create_conservative_retry_policy",

    # Utility functions
    "execute_parallel_tasks_simple",
    "execute_linear_workflow",
    "validate_workflow_definition"
]


def get_version() -> str:
    """Get the workflow engine version"""
    return __version__


def get_supported_features() -> dict:
    """Get list of supported workflow features"""
    return {
        "execution_modes": [mode.value for mode in ExecutionMode],
        "scheduling_policies": [policy.value for policy in SchedulingPolicy],
        "retry_strategies": [strategy.value for strategy in RetryStrategy],
        "state_backends": [backend.value for backend in StateStorageBackend],
        "agent_types": [agent_type.value for agent_type in AgentType],
        "task_types": [task_type.value for task_type in TaskType]
    }