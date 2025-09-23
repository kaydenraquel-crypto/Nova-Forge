"""
Sequential Execution Pattern for Nova Forge Workflows

Implements sequential task execution with dependency resolution, checkpointing,
and failure recovery for reliable workflow processing.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from ..workflow_models import (
    AgentTask,
    TaskResult,
    WorkflowState,
    WorkflowStatus,
    ExecutionResult
)


logger = logging.getLogger(__name__)


@dataclass
class SequentialExecutionConfig:
    """Configuration for sequential execution"""
    enable_checkpointing: bool = True
    checkpoint_interval: int = 1  # Checkpoint after every N tasks
    enable_dependency_resolution: bool = True
    continue_on_failure: bool = False
    task_timeout_seconds: int = 3600
    retry_failed_tasks: bool = True
    max_retry_attempts: int = 3
    dependency_timeout_seconds: int = 300


@dataclass
class TaskExecutionStep:
    """Execution step for a single task"""
    task: AgentTask
    step_number: int
    dependencies_resolved: bool = False
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    result: Optional[TaskResult] = None
    status: str = "pending"
    retry_count: int = 0
    error: Optional[Exception] = None
    artifacts_created: List[str] = field(default_factory=list)


class SequentialExecutionEngine:
    """
    Engine for sequential task execution with dependency management.

    Features:
    - Strict sequential ordering with dependency resolution
    - Automatic checkpointing and recovery
    - Comprehensive error handling and retry logic
    - Progress tracking and detailed logging
    - Artifact management and handoff
    """

    def __init__(self, config: Optional[SequentialExecutionConfig] = None):
        self.config = config or SequentialExecutionConfig()

        # Execution state
        self._execution_steps: List[TaskExecutionStep] = []
        self._completed_steps: Dict[str, TaskExecutionStep] = {}
        self._current_step_index: int = 0
        self._execution_context: Dict[str, Any] = {}

        # Dependency tracking
        self._dependency_graph: Dict[str, Set[str]] = {}
        self._satisfied_dependencies: Set[str] = set()

        # Checkpointing
        self._last_checkpoint_step: int = -1
        self._checkpoint_data: List[Dict[str, Any]] = []

        # Metrics
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None
        self._total_retry_attempts: int = 0

    async def execute_sequential_workflow(
        self,
        tasks: List[AgentTask],
        workflow_state: WorkflowState,
        agent_coordinator,
        progress_callback: Optional[callable] = None
    ) -> ExecutionResult:
        """Execute tasks sequentially with full coordination"""

        self._start_time = datetime.now(datetime.timezone.utc)
        execution_id = workflow_state.execution_id

        try:
            # Initialize execution plan
            await self._initialize_execution_plan(tasks)

            # Resolve dependencies if enabled
            if self.config.enable_dependency_resolution:
                await self._resolve_dependencies()

            # Execute tasks in sequence
            for step_index, step in enumerate(self._execution_steps):
                self._current_step_index = step_index

                # Execute step
                success = await self._execute_step(
                    step,
                    agent_coordinator,
                    workflow_state,
                    progress_callback
                )

                # Handle failure
                if not success:
                    if not self.config.continue_on_failure:
                        logger.error(f"Sequential execution stopped at step {step_index} due to failure")
                        break
                    else:
                        logger.warning(f"Continuing sequential execution despite failure at step {step_index}")

                # Checkpoint if needed
                if self.config.enable_checkpointing:
                    await self._checkpoint_progress(step_index)

                # Update workflow state
                workflow_state.completed_tasks.append(step.task.id)

            # Compile final results
            return await self._compile_execution_results(execution_id)

        except Exception as e:
            logger.error(f"Sequential execution failed: {e}")
            raise
        finally:
            self._end_time = datetime.now(datetime.timezone.utc)

    async def _initialize_execution_plan(self, tasks: List[AgentTask]) -> None:
        """Initialize the execution plan with task ordering"""

        # Build dependency graph
        if self.config.enable_dependency_resolution:
            self._build_dependency_graph(tasks)
            ordered_tasks = self._topological_sort(tasks)
        else:
            ordered_tasks = tasks

        # Create execution steps
        self._execution_steps = [
            TaskExecutionStep(task=task, step_number=i)
            for i, task in enumerate(ordered_tasks)
        ]

        logger.info(f"Initialized sequential execution plan with {len(self._execution_steps)} steps")

    def _build_dependency_graph(self, tasks: List[AgentTask]) -> None:
        """Build dependency graph from tasks"""

        task_map = {task.id: task for task in tasks}

        for task in tasks:
            dependencies = set()
            for dep_id in task.dependencies:
                if dep_id in task_map:
                    dependencies.add(dep_id)
                else:
                    logger.warning(f"Task {task.id} depends on non-existent task {dep_id}")

            self._dependency_graph[task.id] = dependencies

    def _topological_sort(self, tasks: List[AgentTask]) -> List[AgentTask]:
        """Sort tasks based on dependencies using topological sort"""

        # Kahn's algorithm for topological sorting
        task_map = {task.id: task for task in tasks}
        in_degree = {task.id: 0 for task in tasks}

        # Calculate in-degrees
        for task_id, dependencies in self._dependency_graph.items():
            for dep_id in dependencies:
                if dep_id in in_degree:
                    in_degree[dep_id] += 1

        # Find tasks with no dependencies
        queue = [task_id for task_id, degree in in_degree.items() if degree == 0]
        sorted_tasks = []

        while queue:
            current_id = queue.pop(0)
            sorted_tasks.append(task_map[current_id])

            # Update dependencies
            for task_id, dependencies in self._dependency_graph.items():
                if current_id in dependencies:
                    in_degree[task_id] -= 1
                    if in_degree[task_id] == 0:
                        queue.append(task_id)

        # Check for circular dependencies
        if len(sorted_tasks) != len(tasks):
            remaining_tasks = [task for task in tasks if task not in sorted_tasks]
            logger.warning(f"Circular dependencies detected. Remaining tasks: {[t.id for t in remaining_tasks]}")
            # Add remaining tasks to the end
            sorted_tasks.extend(remaining_tasks)

        return sorted_tasks

    async def _resolve_dependencies(self) -> None:
        """Resolve initial dependencies that are already satisfied"""

        # Mark tasks with no dependencies as ready
        for step in self._execution_steps:
            task_id = step.task.id
            dependencies = self._dependency_graph.get(task_id, set())

            if not dependencies:
                step.dependencies_resolved = True
                self._satisfied_dependencies.add(task_id)

        logger.info(f"Resolved initial dependencies for {len(self._satisfied_dependencies)} tasks")

    async def _execute_step(
        self,
        step: TaskExecutionStep,
        agent_coordinator,
        workflow_state: WorkflowState,
        progress_callback: Optional[callable]
    ) -> bool:
        """Execute a single step in the sequential workflow"""

        task = step.task
        step_number = step.step_number

        try:
            # Wait for dependencies
            if not await self._wait_for_dependencies(step):
                step.status = "blocked"
                step.error = Exception("Dependencies not satisfied within timeout")
                return False

            # Update step status
            step.status = "running"
            step.start_time = datetime.now(datetime.timezone.utc)

            logger.info(f"Executing sequential step {step_number}: {task.name}")

            # Assign agent
            agent_id = await agent_coordinator.assign_agent(task)
            if not agent_id:
                raise RuntimeError(f"No available agent for task {task.id}")

            # Execute task with timeout
            result = await asyncio.wait_for(
                agent_coordinator.execute_task(agent_id, task, workflow_state),
                timeout=self.config.task_timeout_seconds
            )

            # Update step with result
            step.result = result
            step.status = "completed"
            step.end_time = datetime.now(datetime.timezone.utc)

            # Track artifacts
            if result.artifacts:
                step.artifacts_created = [artifact.name for artifact in result.artifacts]

            # Mark dependencies as satisfied
            self._satisfied_dependencies.add(task.id)
            self._completed_steps[task.id] = step

            # Update execution context with results
            self._execution_context[task.id] = {
                "result": result,
                "artifacts": step.artifacts_created,
                "execution_time": (step.end_time - step.start_time).total_seconds()
            }

            # Report progress
            if progress_callback:
                progress = self._calculate_progress()
                await progress_callback(progress)

            logger.info(f"Completed sequential step {step_number}: {task.name}")
            return True

        except asyncio.TimeoutError:
            step.status = "timeout"
            step.error = TimeoutError(f"Task {task.id} timed out")
            step.end_time = datetime.now(datetime.timezone.utc)
            logger.error(f"Step {step_number} timed out: {task.name}")
            return await self._handle_step_failure(step, agent_coordinator, workflow_state)

        except Exception as e:
            step.status = "failed"
            step.error = e
            step.end_time = datetime.now(datetime.timezone.utc)
            logger.error(f"Step {step_number} failed: {task.name} - {e}")
            return await self._handle_step_failure(step, agent_coordinator, workflow_state)

    async def _wait_for_dependencies(self, step: TaskExecutionStep) -> bool:
        """Wait for task dependencies to be satisfied"""

        if step.dependencies_resolved:
            return True

        task_id = step.task.id
        dependencies = self._dependency_graph.get(task_id, set())

        if not dependencies:
            step.dependencies_resolved = True
            return True

        # Wait for dependencies with timeout
        start_time = datetime.now(datetime.timezone.utc)
        timeout = self.config.dependency_timeout_seconds

        while (datetime.now(datetime.timezone.utc) - start_time).total_seconds() < timeout:
            unsatisfied = dependencies - self._satisfied_dependencies

            if not unsatisfied:
                step.dependencies_resolved = True
                logger.info(f"Dependencies satisfied for task {task_id}")
                return True

            logger.debug(f"Waiting for dependencies {unsatisfied} for task {task_id}")
            await asyncio.sleep(1)

        logger.error(f"Dependency timeout for task {task_id}. Unsatisfied: {dependencies - self._satisfied_dependencies}")
        return False

    async def _handle_step_failure(
        self,
        step: TaskExecutionStep,
        agent_coordinator,
        workflow_state: WorkflowState
    ) -> bool:
        """Handle step failure with retry logic"""

        if not self.config.retry_failed_tasks:
            return False

        if step.retry_count >= self.config.max_retry_attempts:
            logger.error(f"Max retry attempts reached for task {step.task.id}")
            return False

        # Increment retry count
        step.retry_count += 1
        self._total_retry_attempts += 1

        logger.info(f"Retrying task {step.task.id} (attempt {step.retry_count}/{self.config.max_retry_attempts})")

        # Reset step status for retry
        step.status = "retrying"
        step.start_time = None
        step.end_time = None
        step.result = None

        # Wait before retry (exponential backoff)
        wait_time = min(2 ** step.retry_count, 60)  # Cap at 60 seconds
        await asyncio.sleep(wait_time)

        # Retry execution
        return await self._execute_step_retry(step, agent_coordinator, workflow_state)

    async def _execute_step_retry(
        self,
        step: TaskExecutionStep,
        agent_coordinator,
        workflow_state: WorkflowState
    ) -> bool:
        """Execute step retry with simplified logic"""

        try:
            task = step.task
            step.status = "running"
            step.start_time = datetime.now(datetime.timezone.utc)

            # Assign agent (may be different from previous attempt)
            agent_id = await agent_coordinator.assign_agent(task)
            if not agent_id:
                raise RuntimeError(f"No available agent for retry of task {task.id}")

            # Execute with timeout
            result = await asyncio.wait_for(
                agent_coordinator.execute_task(agent_id, task, workflow_state),
                timeout=self.config.task_timeout_seconds
            )

            # Update step
            step.result = result
            step.status = "completed"
            step.end_time = datetime.now(datetime.timezone.utc)

            # Mark as satisfied
            self._satisfied_dependencies.add(task.id)
            self._completed_steps[task.id] = step

            logger.info(f"Successfully retried task {task.id}")
            return True

        except Exception as e:
            step.status = "failed"
            step.error = e
            step.end_time = datetime.now(datetime.timezone.utc)
            logger.error(f"Retry failed for task {step.task.id}: {e}")
            return False

    async def _checkpoint_progress(self, step_index: int) -> None:
        """Create checkpoint of current progress"""

        if (step_index - self._last_checkpoint_step) >= self.config.checkpoint_interval:
            checkpoint_data = {
                "step_index": step_index,
                "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
                "completed_tasks": list(self._satisfied_dependencies),
                "execution_context": self._execution_context.copy(),
                "total_retry_attempts": self._total_retry_attempts
            }

            self._checkpoint_data.append(checkpoint_data)
            self._last_checkpoint_step = step_index

            logger.debug(f"Created checkpoint at step {step_index}")

    def _calculate_progress(self) -> Dict[str, Any]:
        """Calculate current execution progress"""

        total_steps = len(self._execution_steps)
        completed_steps = len(self._completed_steps)
        current_step = self._current_step_index

        progress_percentage = (completed_steps / total_steps * 100) if total_steps > 0 else 0

        return {
            "total_steps": total_steps,
            "completed_steps": completed_steps,
            "current_step": current_step,
            "progress_percentage": progress_percentage,
            "retry_attempts": self._total_retry_attempts,
            "dependencies_satisfied": len(self._satisfied_dependencies)
        }

    async def _compile_execution_results(self, execution_id: str) -> ExecutionResult:
        """Compile final execution results"""

        successful_results = {}
        errors = []
        artifacts = []

        # Process all steps
        for step in self._execution_steps:
            if step.status == "completed" and step.result:
                successful_results[step.task.id] = step.result
                artifacts.extend(step.result.artifacts)
            elif step.status in ["failed", "timeout", "blocked"]:
                error_info = {
                    "task_id": step.task.id,
                    "step_number": step.step_number,
                    "error": str(step.error) if step.error else "Unknown error",
                    "timestamp": step.end_time.isoformat() if step.end_time else None,
                    "retry_count": step.retry_count,
                    "status": step.status
                }
                errors.append(error_info)

        # Calculate metrics
        total_tasks = len(self._execution_steps)
        completed_count = len(self._completed_steps)
        failed_count = len(errors)
        success = failed_count == 0

        duration = 0.0
        if self._start_time and self._end_time:
            duration = (self._end_time - self._start_time).total_seconds()

        result = ExecutionResult(
            execution_id=execution_id,
            success=success,
            results=successful_results,
            artifacts=artifacts,
            errors=errors,
            duration_seconds=duration,
            tasks_completed=completed_count,
            tasks_failed=failed_count,
            metadata={
                "execution_pattern": "sequential",
                "dependency_resolution_enabled": self.config.enable_dependency_resolution,
                "checkpointing_enabled": self.config.enable_checkpointing,
                "continue_on_failure": self.config.continue_on_failure,
                "total_retry_attempts": self._total_retry_attempts,
                "checkpoints_created": len(self._checkpoint_data),
                "average_step_duration": duration / total_tasks if total_tasks > 0 else 0,
                "dependencies_resolved": len(self._satisfied_dependencies)
            }
        )

        logger.info(f"Sequential execution completed: {completed_count}/{total_tasks} tasks successful")
        return result

    def get_execution_status(self) -> Dict[str, Any]:
        """Get current execution status"""

        return {
            "current_step": self._current_step_index,
            "total_steps": len(self._execution_steps),
            "completed_steps": len(self._completed_steps),
            "satisfied_dependencies": len(self._satisfied_dependencies),
            "total_retry_attempts": self._total_retry_attempts,
            "checkpoint_count": len(self._checkpoint_data),
            "is_running": self._start_time is not None and self._end_time is None
        }

    async def resume_from_checkpoint(
        self,
        checkpoint_index: int,
        agent_coordinator,
        workflow_state: WorkflowState
    ) -> Optional[ExecutionResult]:
        """Resume execution from a specific checkpoint"""

        if checkpoint_index >= len(self._checkpoint_data):
            logger.error(f"Invalid checkpoint index: {checkpoint_index}")
            return None

        checkpoint = self._checkpoint_data[checkpoint_index]

        # Restore state
        self._current_step_index = checkpoint["step_index"]
        self._satisfied_dependencies = set(checkpoint["completed_tasks"])
        self._execution_context = checkpoint["execution_context"]
        self._total_retry_attempts = checkpoint["total_retry_attempts"]

        logger.info(f"Resuming execution from checkpoint {checkpoint_index} at step {self._current_step_index}")

        # Continue execution from checkpoint
        for step_index in range(self._current_step_index + 1, len(self._execution_steps)):
            step = self._execution_steps[step_index]
            self._current_step_index = step_index

            success = await self._execute_step(step, agent_coordinator, workflow_state, None)

            if not success and not self.config.continue_on_failure:
                break

        return await self._compile_execution_results(workflow_state.execution_id)


# Utility functions for sequential execution

def create_sequential_execution_config(
    enable_checkpointing: bool = True,
    enable_dependencies: bool = True,
    continue_on_failure: bool = False,
    max_retries: int = 3
) -> SequentialExecutionConfig:
    """Create sequential execution configuration"""

    return SequentialExecutionConfig(
        enable_checkpointing=enable_checkpointing,
        enable_dependency_resolution=enable_dependencies,
        continue_on_failure=continue_on_failure,
        max_retry_attempts=max_retries,
        retry_failed_tasks=True
    )


async def execute_linear_workflow(
    tasks: List[AgentTask],
    agent_coordinator,
    workflow_state: WorkflowState,
    config: Optional[SequentialExecutionConfig] = None
) -> ExecutionResult:
    """Execute a simple linear workflow without dependencies"""

    # Disable dependency resolution for linear workflow
    linear_config = config or SequentialExecutionConfig()
    linear_config.enable_dependency_resolution = False

    engine = SequentialExecutionEngine(linear_config)
    return await engine.execute_sequential_workflow(
        tasks,
        workflow_state,
        agent_coordinator
    )