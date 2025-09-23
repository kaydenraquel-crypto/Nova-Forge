"""
Conditional Execution Pattern for Nova Forge Workflows

Implements conditional workflow execution with dynamic routing, rule evaluation,
and branch management for complex decision-driven workflows.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Union
import re
import json

from ..workflow_models import (
    AgentTask,
    TaskResult,
    WorkflowState,
    WorkflowStatus,
    ExecutionResult,
    ConditionalBranch,
    ConditionGroup
)


logger = logging.getLogger(__name__)


class ConditionType(Enum):
    """Types of conditions for evaluation"""
    EXPRESSION = "expression"  # Python expression
    REGEX = "regex"           # Regular expression match
    THRESHOLD = "threshold"   # Numeric threshold
    STATE_CHECK = "state_check"  # Workflow state condition
    CUSTOM = "custom"         # Custom condition function


class ConditionOperator(Enum):
    """Logical operators for combining conditions"""
    AND = "and"
    OR = "or"
    NOT = "not"
    XOR = "xor"


@dataclass
class ConditionRule:
    """Individual condition rule"""
    name: str
    condition_type: ConditionType
    expression: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    weight: float = 1.0
    description: Optional[str] = None


@dataclass
class ConditionEvaluation:
    """Result of condition evaluation"""
    rule_name: str
    result: bool
    confidence: float = 1.0
    execution_time_ms: float = 0.0
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BranchExecutionResult:
    """Result of executing a conditional branch"""
    branch_id: str
    condition_met: bool
    tasks_executed: List[str]
    results: Dict[str, TaskResult]
    execution_time_seconds: float
    errors: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ConditionalExecutionConfig:
    """Configuration for conditional execution"""
    default_branch_enabled: bool = True
    parallel_condition_evaluation: bool = True
    condition_timeout_seconds: float = 30.0
    branch_timeout_seconds: int = 3600
    enable_condition_caching: bool = True
    max_evaluation_depth: int = 10
    strict_condition_validation: bool = True


class ConditionalExecutionEngine:
    """
    Engine for conditional workflow execution with dynamic branching.

    Features:
    - Dynamic condition evaluation with multiple types
    - Parallel condition checking for performance
    - Branch routing and execution management
    - Comprehensive condition result tracking
    - Custom condition function support
    """

    def __init__(self, config: Optional[ConditionalExecutionConfig] = None):
        self.config = config or ConditionalExecutionConfig()

        # Condition evaluation
        self._condition_rules: Dict[str, ConditionRule] = {}
        self._condition_cache: Dict[str, ConditionEvaluation] = {}
        self._custom_conditions: Dict[str, Callable] = {}

        # Execution state
        self._active_branches: Dict[str, BranchExecutionResult] = {}
        self._evaluation_history: List[ConditionEvaluation] = []

        # Metrics
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None

    async def execute_conditional_workflow(
        self,
        condition_groups: List[ConditionGroup],
        workflow_state: WorkflowState,
        agent_coordinator,
        progress_callback: Optional[callable] = None
    ) -> ExecutionResult:
        """Execute conditional workflow with dynamic branching"""

        self._start_time = datetime.now(datetime.timezone.utc)
        execution_id = workflow_state.execution_id

        try:
            results = {}
            errors = []
            artifacts = []

            # Process each condition group
            for group in condition_groups:
                logger.info(f"Processing condition group: {group.id}")

                # Evaluate condition group
                branch_result = await self._process_condition_group(
                    group,
                    workflow_state,
                    agent_coordinator,
                    progress_callback
                )

                if branch_result:
                    results.update(branch_result.results)
                    errors.extend(branch_result.errors)

                    # Collect artifacts from results
                    for task_result in branch_result.results.values():
                        artifacts.extend(task_result.artifacts)

            # Compile final results
            return await self._compile_conditional_results(
                execution_id,
                results,
                errors,
                artifacts
            )

        except Exception as e:
            logger.error(f"Conditional execution failed: {e}")
            raise
        finally:
            self._end_time = datetime.now(datetime.timezone.utc)

    async def _process_condition_group(
        self,
        group: ConditionGroup,
        workflow_state: WorkflowState,
        agent_coordinator,
        progress_callback: Optional[callable]
    ) -> Optional[BranchExecutionResult]:
        """Process a single condition group"""

        try:
            # Evaluate main condition
            condition_met = await self._evaluate_condition(
                group.condition,
                workflow_state
            )

            if condition_met:
                # Execute matching branch
                for branch in group.branches:
                    if await self._evaluate_condition(branch.condition, workflow_state):
                        return await self._execute_branch(
                            branch,
                            workflow_state,
                            agent_coordinator,
                            progress_callback
                        )

            # Execute default branch if available and no other branch matched
            if group.default_branch:
                logger.info(f"Executing default branch for group {group.id}")
                return await self._execute_branch(
                    group.default_branch,
                    workflow_state,
                    agent_coordinator,
                    progress_callback
                )

            logger.info(f"No matching branch found for condition group {group.id}")
            return None

        except Exception as e:
            logger.error(f"Error processing condition group {group.id}: {e}")
            return None

    async def _evaluate_condition(
        self,
        condition: str,
        workflow_state: WorkflowState,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Evaluate a condition expression"""

        start_time = datetime.now(datetime.timezone.utc)

        try:
            # Check cache first
            cache_key = f"{condition}:{hash(str(workflow_state.metadata))}"
            if self.config.enable_condition_caching and cache_key in self._condition_cache:
                cached_result = self._condition_cache[cache_key]
                logger.debug(f"Using cached condition result for: {condition}")
                return cached_result.result

            # Prepare evaluation context
            eval_context = self._prepare_evaluation_context(workflow_state, context)

            # Evaluate condition based on type
            result = await self._evaluate_condition_expression(condition, eval_context)

            # Record evaluation
            execution_time = (datetime.now(datetime.timezone.utc) - start_time).total_seconds() * 1000
            evaluation = ConditionEvaluation(
                rule_name=condition,
                result=result,
                execution_time_ms=execution_time
            )

            self._evaluation_history.append(evaluation)

            # Cache result
            if self.config.enable_condition_caching:
                self._condition_cache[cache_key] = evaluation

            logger.debug(f"Condition '{condition}' evaluated to: {result}")
            return result

        except Exception as e:
            execution_time = (datetime.now(datetime.timezone.utc) - start_time).total_seconds() * 1000
            error_evaluation = ConditionEvaluation(
                rule_name=condition,
                result=False,
                execution_time_ms=execution_time,
                error=str(e)
            )

            self._evaluation_history.append(error_evaluation)
            logger.error(f"Condition evaluation failed for '{condition}': {e}")
            return False

    def _prepare_evaluation_context(
        self,
        workflow_state: WorkflowState,
        additional_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Prepare context for condition evaluation"""

        context = {
            # Workflow state
            "status": workflow_state.status.value,
            "completed_tasks": workflow_state.completed_tasks,
            "failed_tasks": workflow_state.failed_tasks,
            "active_tasks": workflow_state.active_tasks,
            "execution_id": workflow_state.execution_id,
            "workflow_id": workflow_state.workflow_id,

            # Results
            "results": {k: v.__dict__ for k, v in workflow_state.results.items()},
            "errors": workflow_state.errors,

            # Timing
            "started_at": workflow_state.started_at,
            "completed_at": workflow_state.completed_at,

            # Metadata
            "metadata": workflow_state.metadata,

            # Utility functions
            "len": len,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "any": any,
            "all": all,
            "sum": sum,
            "max": max,
            "min": min
        }

        # Add additional context if provided
        if additional_context:
            context.update(additional_context)

        return context

    async def _evaluate_condition_expression(
        self,
        condition: str,
        context: Dict[str, Any]
    ) -> bool:
        """Evaluate condition expression safely"""

        try:
            # Detect condition type
            condition_type = self._detect_condition_type(condition)

            if condition_type == ConditionType.EXPRESSION:
                return await self._evaluate_python_expression(condition, context)
            elif condition_type == ConditionType.REGEX:
                return await self._evaluate_regex_condition(condition, context)
            elif condition_type == ConditionType.THRESHOLD:
                return await self._evaluate_threshold_condition(condition, context)
            elif condition_type == ConditionType.STATE_CHECK:
                return await self._evaluate_state_condition(condition, context)
            else:
                # Default to Python expression
                return await self._evaluate_python_expression(condition, context)

        except Exception as e:
            logger.error(f"Error evaluating condition expression '{condition}': {e}")
            return False

    def _detect_condition_type(self, condition: str) -> ConditionType:
        """Detect the type of condition based on pattern"""

        condition = condition.strip()

        # Regex pattern detection
        if condition.startswith("regex:") or condition.startswith("match:"):
            return ConditionType.REGEX

        # Threshold pattern detection
        if any(op in condition for op in [">=", "<=", ">", "<", "=="]) and any(
            word in condition for word in ["count", "length", "size", "duration"]
        ):
            return ConditionType.THRESHOLD

        # State check pattern detection
        if condition.startswith("state.") or "status ==" in condition:
            return ConditionType.STATE_CHECK

        # Default to expression
        return ConditionType.EXPRESSION

    async def _evaluate_python_expression(
        self,
        condition: str,
        context: Dict[str, Any]
    ) -> bool:
        """Evaluate Python expression safely"""

        try:
            # Basic security: restrict dangerous functions
            restricted_names = {"__import__", "__builtins__", "eval", "exec", "open", "file"}

            if any(name in condition for name in restricted_names):
                raise ValueError(f"Restricted function detected in condition: {condition}")

            # Evaluate with timeout
            result = await asyncio.wait_for(
                asyncio.to_thread(eval, condition, {"__builtins__": {}}, context),
                timeout=self.config.condition_timeout_seconds
            )

            return bool(result)

        except asyncio.TimeoutError:
            logger.error(f"Condition evaluation timeout: {condition}")
            return False
        except Exception as e:
            logger.error(f"Python expression evaluation failed: {e}")
            return False

    async def _evaluate_regex_condition(
        self,
        condition: str,
        context: Dict[str, Any]
    ) -> bool:
        """Evaluate regex-based condition"""

        try:
            # Parse regex condition (format: "regex:pattern:target_field")
            parts = condition.split(":", 2)
            if len(parts) < 3:
                return False

            pattern = parts[1]
            target_field = parts[2]

            # Get target value from context
            target_value = context.get(target_field, "")
            if not isinstance(target_value, str):
                target_value = str(target_value)

            # Evaluate regex
            return bool(re.search(pattern, target_value))

        except Exception as e:
            logger.error(f"Regex condition evaluation failed: {e}")
            return False

    async def _evaluate_threshold_condition(
        self,
        condition: str,
        context: Dict[str, Any]
    ) -> bool:
        """Evaluate threshold-based condition"""

        try:
            # Simple threshold evaluation
            return await self._evaluate_python_expression(condition, context)

        except Exception as e:
            logger.error(f"Threshold condition evaluation failed: {e}")
            return False

    async def _evaluate_state_condition(
        self,
        condition: str,
        context: Dict[str, Any]
    ) -> bool:
        """Evaluate workflow state condition"""

        try:
            # State conditions are typically Python expressions
            return await self._evaluate_python_expression(condition, context)

        except Exception as e:
            logger.error(f"State condition evaluation failed: {e}")
            return False

    async def _execute_branch(
        self,
        branch: ConditionalBranch,
        workflow_state: WorkflowState,
        agent_coordinator,
        progress_callback: Optional[callable]
    ) -> BranchExecutionResult:
        """Execute a conditional branch"""

        branch_id = f"branch_{hash(branch.condition)}"
        start_time = datetime.now(datetime.timezone.utc)

        logger.info(f"Executing branch: {branch.description or branch.condition}")

        try:
            results = {}
            errors = []
            executed_tasks = []

            # Execute branch tasks
            for task in branch.tasks:
                try:
                    # Assign agent
                    agent_id = await agent_coordinator.assign_agent(task)
                    if not agent_id:
                        raise RuntimeError(f"No available agent for task {task.id}")

                    # Execute task
                    result = await asyncio.wait_for(
                        agent_coordinator.execute_task(agent_id, task, workflow_state),
                        timeout=self.config.branch_timeout_seconds
                    )

                    results[task.id] = result
                    executed_tasks.append(task.id)

                    # Update workflow state
                    workflow_state.completed_tasks.append(task.id)
                    workflow_state.results[task.id] = result

                    logger.info(f"Completed branch task: {task.name}")

                except Exception as e:
                    error_info = {
                        "task_id": task.id,
                        "error": str(e),
                        "timestamp": datetime.now(datetime.timezone.utc).isoformat()
                    }
                    errors.append(error_info)
                    workflow_state.failed_tasks.append(task.id)
                    logger.error(f"Branch task failed: {task.name} - {e}")

                # Report progress
                if progress_callback:
                    progress = {
                        "branch_id": branch_id,
                        "tasks_completed": len(executed_tasks),
                        "total_tasks": len(branch.tasks),
                        "current_task": task.name
                    }
                    await progress_callback(progress)

            # Calculate execution time
            execution_time = (datetime.now(datetime.timezone.utc) - start_time).total_seconds()

            branch_result = BranchExecutionResult(
                branch_id=branch_id,
                condition_met=True,
                tasks_executed=executed_tasks,
                results=results,
                execution_time_seconds=execution_time,
                errors=errors
            )

            self._active_branches[branch_id] = branch_result

            logger.info(f"Branch execution completed: {len(executed_tasks)} tasks executed")
            return branch_result

        except Exception as e:
            execution_time = (datetime.now(datetime.timezone.utc) - start_time).total_seconds()
            logger.error(f"Branch execution failed: {e}")

            return BranchExecutionResult(
                branch_id=branch_id,
                condition_met=True,
                tasks_executed=[],
                results={},
                execution_time_seconds=execution_time,
                errors=[{"error": str(e), "timestamp": datetime.now(datetime.timezone.utc).isoformat()}]
            )

    async def _compile_conditional_results(
        self,
        execution_id: str,
        results: Dict[str, TaskResult],
        errors: List[Dict[str, Any]],
        artifacts: List[Any]
    ) -> ExecutionResult:
        """Compile final conditional execution results"""

        success = len(errors) == 0
        duration = 0.0

        if self._start_time and self._end_time:
            duration = (self._end_time - self._start_time).total_seconds()

        # Calculate metrics
        total_evaluations = len(self._evaluation_history)
        successful_evaluations = len([e for e in self._evaluation_history if not e.error])
        avg_evaluation_time = (
            sum(e.execution_time_ms for e in self._evaluation_history) / total_evaluations
            if total_evaluations > 0 else 0
        )

        result = ExecutionResult(
            execution_id=execution_id,
            success=success,
            results=results,
            artifacts=artifacts,
            errors=errors,
            duration_seconds=duration,
            tasks_completed=len(results),
            tasks_failed=len(errors),
            metadata={
                "execution_pattern": "conditional",
                "total_condition_evaluations": total_evaluations,
                "successful_evaluations": successful_evaluations,
                "evaluation_success_rate": (successful_evaluations / total_evaluations * 100) if total_evaluations > 0 else 0,
                "average_evaluation_time_ms": avg_evaluation_time,
                "branches_executed": len(self._active_branches),
                "condition_cache_enabled": self.config.enable_condition_caching,
                "cache_size": len(self._condition_cache)
            }
        )

        logger.info(f"Conditional execution completed: {len(results)} tasks successful, {len(errors)} failed")
        return result

    def register_custom_condition(self, name: str, condition_func: Callable) -> None:
        """Register a custom condition function"""

        self._custom_conditions[name] = condition_func
        logger.info(f"Registered custom condition: {name}")

    def get_evaluation_history(self) -> List[ConditionEvaluation]:
        """Get condition evaluation history"""
        return self._evaluation_history.copy()

    def get_execution_status(self) -> Dict[str, Any]:
        """Get current execution status"""

        return {
            "active_branches": len(self._active_branches),
            "total_evaluations": len(self._evaluation_history),
            "cache_size": len(self._condition_cache),
            "custom_conditions": len(self._custom_conditions),
            "is_running": self._start_time is not None and self._end_time is None
        }

    def clear_condition_cache(self) -> None:
        """Clear condition evaluation cache"""
        self._condition_cache.clear()
        logger.info("Condition cache cleared")


# Utility functions for conditional execution

def create_conditional_execution_config(
    enable_caching: bool = True,
    parallel_evaluation: bool = True,
    condition_timeout: float = 30.0
) -> ConditionalExecutionConfig:
    """Create conditional execution configuration"""

    return ConditionalExecutionConfig(
        enable_condition_caching=enable_caching,
        parallel_condition_evaluation=parallel_evaluation,
        condition_timeout_seconds=condition_timeout,
        default_branch_enabled=True
    )


def create_simple_condition_group(
    condition: str,
    true_tasks: List[AgentTask],
    false_tasks: Optional[List[AgentTask]] = None,
    group_id: Optional[str] = None
) -> ConditionGroup:
    """Create a simple condition group with true/false branches"""

    branches = [
        ConditionalBranch(
            condition="True",  # Always execute if main condition is met
            tasks=true_tasks,
            description="True branch"
        )
    ]

    default_branch = None
    if false_tasks:
        default_branch = ConditionalBranch(
            condition="False",
            tasks=false_tasks,
            description="False branch"
        )

    return ConditionGroup(
        id=group_id or f"condition_{hash(condition)}",
        condition=condition,
        branches=branches,
        default_branch=default_branch
    )


def create_multi_branch_condition_group(
    condition_branches: List[Tuple[str, List[AgentTask]]],
    default_tasks: Optional[List[AgentTask]] = None,
    group_id: Optional[str] = None
) -> ConditionGroup:
    """Create condition group with multiple branches"""

    branches = []
    main_conditions = []

    for condition, tasks in condition_branches:
        branches.append(ConditionalBranch(
            condition=condition,
            tasks=tasks,
            description=f"Branch: {condition}"
        ))
        main_conditions.append(condition)

    # Main condition is OR of all branch conditions
    main_condition = " or ".join(f"({cond})" for cond in main_conditions)

    default_branch = None
    if default_tasks:
        default_branch = ConditionalBranch(
            condition="True",
            tasks=default_tasks,
            description="Default branch"
        )

    return ConditionGroup(
        id=group_id or f"multi_branch_{hash(main_condition)}",
        condition=main_condition,
        branches=branches,
        default_branch=default_branch
    )