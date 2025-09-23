"""
Nova Forge Workflow Execution Patterns

This package provides execution patterns for different workflow types,
including parallel, sequential, conditional, and retry patterns.
"""

from .parallel_execution import (
    ParallelExecutionEngine,
    ParallelExecutionConfig,
    execute_parallel_tasks_simple,
    create_parallel_execution_config,
    execute_task_batches
)

from .sequential_execution import (
    SequentialExecutionEngine,
    SequentialExecutionConfig,
    create_sequential_execution_config,
    execute_linear_workflow
)

from .conditional_execution import (
    ConditionalExecutionEngine,
    ConditionalExecutionConfig,
    ConditionType,
    create_conditional_execution_config,
    create_simple_condition_group,
    create_multi_branch_condition_group
)

from .retry_patterns import (
    RetryEngine,
    RetryStrategy,
    FailureType,
    CircuitState,
    create_retry_policy,
    create_aggressive_retry_policy,
    create_conservative_retry_policy,
    execute_with_simple_retry,
    BulkRetryManager
)

__all__ = [
    # Parallel execution
    "ParallelExecutionEngine",
    "ParallelExecutionConfig",
    "execute_parallel_tasks_simple",
    "create_parallel_execution_config",
    "execute_task_batches",

    # Sequential execution
    "SequentialExecutionEngine",
    "SequentialExecutionConfig",
    "create_sequential_execution_config",
    "execute_linear_workflow",

    # Conditional execution
    "ConditionalExecutionEngine",
    "ConditionalExecutionConfig",
    "ConditionType",
    "create_conditional_execution_config",
    "create_simple_condition_group",
    "create_multi_branch_condition_group",

    # Retry patterns
    "RetryEngine",
    "RetryStrategy",
    "FailureType",
    "CircuitState",
    "create_retry_policy",
    "create_aggressive_retry_policy",
    "create_conservative_retry_policy",
    "execute_with_simple_retry",
    "BulkRetryManager"
]