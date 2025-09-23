"""
Parallel Execution Pattern for Nova Forge Workflows

Implements parallel task execution with resource coordination, synchronization,
and failure handling for maximum throughput.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict

from ..workflow_models import (
    AgentTask,
    TaskResult,
    WorkflowState,
    WorkflowStatus,
    ExecutionResult
)


logger = logging.getLogger(__name__)


@dataclass
class ParallelExecutionConfig:
    """Configuration for parallel execution"""
    max_concurrent_tasks: int = 5
    task_timeout_seconds: int = 3600
    enable_early_termination: bool = True
    failure_threshold: float = 0.5  # Stop if > 50% of tasks fail
    coordination_interval: float = 1.0
    resource_balancing: bool = True


@dataclass
class TaskExecutionContext:
    """Context for individual task execution"""
    task: AgentTask
    assigned_agent: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    status: str = "pending"
    result: Optional[TaskResult] = None
    error: Optional[Exception] = None
    retry_count: int = 0


class ParallelExecutionEngine:
    """
    Engine for parallel task execution with intelligent coordination.

    Features:
    - Concurrent task execution with configurable limits
    - Resource-aware scheduling
    - Dynamic load balancing
    - Failure isolation and recovery
    - Early termination on critical failures
    """

    def __init__(self, config: Optional[ParallelExecutionConfig] = None):
        self.config = config or ParallelExecutionConfig()

        # Execution state
        self._running_tasks: Dict[str, TaskExecutionContext] = {}
        self._completed_tasks: Dict[str, TaskExecutionContext] = {}
        self._failed_tasks: Dict[str, TaskExecutionContext] = {}
        self._task_queue: asyncio.Queue = asyncio.Queue()

        # Coordination
        self._execution_semaphore = asyncio.Semaphore(self.config.max_concurrent_tasks)
        self._coordination_event = asyncio.Event()
        self._shutdown_event = asyncio.Event()

        # Metrics
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None
        self._resource_usage: Dict[str, float] = defaultdict(float)

    async def execute_parallel_workflow(
        self,
        tasks: List[AgentTask],
        workflow_state: WorkflowState,
        agent_coordinator,
        progress_callback: Optional[callable] = None
    ) -> ExecutionResult:
        """Execute tasks in parallel with coordination"""

        self._start_time = datetime.now(datetime.timezone.utc)
        execution_id = workflow_state.execution_id

        try:
            # Initialize task contexts
            task_contexts = {
                task.id: TaskExecutionContext(task=task)
                for task in tasks
            }

            # Start coordination loop
            coordination_task = asyncio.create_task(
                self._coordination_loop(task_contexts, progress_callback)
            )

            # Create task execution coroutines
            execution_tasks = []
            for task in tasks:
                execution_tasks.append(
                    self._execute_task_with_coordination(
                        task_contexts[task.id],
                        agent_coordinator,
                        workflow_state
                    )
                )

            # Wait for all tasks to complete or early termination
            await asyncio.gather(*execution_tasks, return_exceptions=True)

            # Stop coordination
            self._coordination_event.set()
            await coordination_task

            # Compile results
            return await self._compile_execution_results(execution_id, task_contexts)

        except Exception as e:
            logger.error(f"Parallel execution failed: {e}")
            raise
        finally:
            self._end_time = datetime.now(datetime.timezone.utc)
            self._shutdown_event.set()

    async def _execute_task_with_coordination(
        self,
        context: TaskExecutionContext,
        agent_coordinator,
        workflow_state: WorkflowState
    ) -> None:
        """Execute a single task with coordination"""

        task = context.task

        try:
            # Wait for execution slot
            async with self._execution_semaphore:
                # Check for early termination
                if self._shutdown_event.is_set():
                    context.status = "cancelled"
                    return

                # Update context
                context.status = "running"
                context.start_time = datetime.now(datetime.timezone.utc)
                self._running_tasks[task.id] = context

                logger.info(f"Starting parallel execution of task {task.id}")

                # Assign agent
                agent_id = await agent_coordinator.assign_agent(task)
                if not agent_id:
                    raise RuntimeError(f"No available agent for task {task.id}")

                context.assigned_agent = agent_id

                # Execute task
                result = await asyncio.wait_for(
                    agent_coordinator.execute_task(agent_id, task, workflow_state),
                    timeout=self.config.task_timeout_seconds
                )

                # Update context with result
                context.result = result
                context.status = "completed"
                context.end_time = datetime.now(datetime.timezone.utc)

                # Move to completed
                self._completed_tasks[task.id] = context
                if task.id in self._running_tasks:
                    del self._running_tasks[task.id]

                logger.info(f"Completed parallel execution of task {task.id}")

        except asyncio.TimeoutError:
            context.status = "timeout"
            context.error = TimeoutError(f"Task {task.id} timed out")
            self._failed_tasks[task.id] = context
            logger.error(f"Task {task.id} timed out during parallel execution")

        except Exception as e:
            context.status = "failed"
            context.error = e
            context.end_time = datetime.now(datetime.timezone.utc)
            self._failed_tasks[task.id] = context
            logger.error(f"Task {task.id} failed during parallel execution: {e}")

        finally:
            # Cleanup
            if task.id in self._running_tasks:
                del self._running_tasks[task.id]

    async def _coordination_loop(
        self,
        task_contexts: Dict[str, TaskExecutionContext],
        progress_callback: Optional[callable]
    ) -> None:
        """Coordination loop for monitoring and control"""

        while not self._coordination_event.is_set():
            try:
                # Check progress and failures
                await self._check_execution_progress(task_contexts)

                # Report progress
                if progress_callback:
                    progress = self._calculate_progress(task_contexts)
                    await progress_callback(progress)

                # Check failure threshold
                if self._should_terminate_early(task_contexts):
                    logger.warning("Early termination triggered due to failure threshold")
                    self._shutdown_event.set()
                    break

                # Resource balancing
                if self.config.resource_balancing:
                    await self._balance_resources()

                await asyncio.sleep(self.config.coordination_interval)

            except Exception as e:
                logger.error(f"Error in coordination loop: {e}")
                await asyncio.sleep(self.config.coordination_interval)

    async def _check_execution_progress(
        self,
        task_contexts: Dict[str, TaskExecutionContext]
    ) -> None:
        """Check execution progress and handle issues"""

        current_time = datetime.now(datetime.timezone.utc)

        # Check for stuck tasks
        for task_id, context in self._running_tasks.items():
            if context.start_time:
                execution_time = (current_time - context.start_time).total_seconds()

                # Log progress for long-running tasks
                if execution_time > 300:  # 5 minutes
                    logger.info(f"Task {task_id} has been running for {execution_time:.1f} seconds")

    def _calculate_progress(self, task_contexts: Dict[str, TaskExecutionContext]) -> Dict[str, Any]:
        """Calculate execution progress"""

        total_tasks = len(task_contexts)
        completed = len(self._completed_tasks)
        failed = len(self._failed_tasks)
        running = len(self._running_tasks)
        pending = total_tasks - completed - failed - running

        progress_percentage = (completed + failed) / total_tasks * 100 if total_tasks > 0 else 0

        return {
            "total_tasks": total_tasks,
            "completed": completed,
            "failed": failed,
            "running": running,
            "pending": pending,
            "progress_percentage": progress_percentage,
            "success_rate": completed / (completed + failed) * 100 if (completed + failed) > 0 else 0
        }

    def _should_terminate_early(self, task_contexts: Dict[str, TaskExecutionContext]) -> bool:
        """Check if early termination should be triggered"""

        if not self.config.enable_early_termination:
            return False

        total_tasks = len(task_contexts)
        failed_tasks = len(self._failed_tasks)

        if total_tasks == 0:
            return False

        failure_rate = failed_tasks / total_tasks

        # Terminate if failure rate exceeds threshold and we have some results
        return (failure_rate > self.config.failure_threshold and
                (failed_tasks + len(self._completed_tasks)) > total_tasks * 0.3)

    async def _balance_resources(self) -> None:
        """Balance resource allocation across running tasks"""

        # This would implement sophisticated resource balancing
        # For now, just log resource usage
        if self._running_tasks:
            avg_memory_per_task = sum(self._resource_usage.values()) / len(self._running_tasks)
            logger.debug(f"Average resource usage per task: {avg_memory_per_task:.2f}")

    async def _compile_execution_results(
        self,
        execution_id: str,
        task_contexts: Dict[str, TaskExecutionContext]
    ) -> ExecutionResult:
        """Compile final execution results"""

        successful_results = {}
        errors = []
        artifacts = []

        # Process completed tasks
        for task_id, context in self._completed_tasks.items():
            if context.result:
                successful_results[task_id] = context.result
                artifacts.extend(context.result.artifacts)

        # Process failed tasks
        for task_id, context in self._failed_tasks.items():
            error_info = {
                "task_id": task_id,
                "error": str(context.error) if context.error else "Unknown error",
                "timestamp": context.end_time.isoformat() if context.end_time else None,
                "retry_count": context.retry_count
            }
            errors.append(error_info)

        # Calculate metrics
        total_tasks = len(task_contexts)
        completed_count = len(self._completed_tasks)
        failed_count = len(self._failed_tasks)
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
                "execution_pattern": "parallel",
                "max_concurrent_tasks": self.config.max_concurrent_tasks,
                "early_termination_enabled": self.config.enable_early_termination,
                "resource_balancing_enabled": self.config.resource_balancing,
                "average_task_duration": duration / total_tasks if total_tasks > 0 else 0,
                "task_success_rate": completed_count / total_tasks * 100 if total_tasks > 0 else 0
            }
        )

        logger.info(f"Parallel execution completed: {completed_count}/{total_tasks} tasks successful")
        return result

    def get_execution_status(self) -> Dict[str, Any]:
        """Get current execution status"""

        return {
            "running_tasks": len(self._running_tasks),
            "completed_tasks": len(self._completed_tasks),
            "failed_tasks": len(self._failed_tasks),
            "start_time": self._start_time.isoformat() if self._start_time else None,
            "is_running": bool(self._running_tasks),
            "resource_usage": dict(self._resource_usage)
        }

    async def cancel_execution(self) -> None:
        """Cancel ongoing parallel execution"""

        logger.info("Cancelling parallel execution")
        self._shutdown_event.set()
        self._coordination_event.set()

        # Mark running tasks as cancelled
        for context in self._running_tasks.values():
            context.status = "cancelled"
            context.end_time = datetime.now(datetime.timezone.utc)


# Utility functions for parallel execution patterns

async def execute_parallel_tasks_simple(
    tasks: List[AgentTask],
    agent_coordinator,
    workflow_state: WorkflowState,
    max_concurrent: int = 5
) -> List[TaskResult]:
    """Simple parallel task execution without advanced coordination"""

    semaphore = asyncio.Semaphore(max_concurrent)

    async def execute_single_task(task: AgentTask) -> TaskResult:
        async with semaphore:
            agent_id = await agent_coordinator.assign_agent(task)
            if not agent_id:
                raise RuntimeError(f"No available agent for task {task.id}")

            return await agent_coordinator.execute_task(agent_id, task, workflow_state)

    # Execute all tasks concurrently
    results = await asyncio.gather(
        *[execute_single_task(task) for task in tasks],
        return_exceptions=True
    )

    # Filter out exceptions and return successful results
    successful_results = []
    for result in results:
        if isinstance(result, TaskResult):
            successful_results.append(result)
        else:
            logger.error(f"Task execution failed: {result}")

    return successful_results


def create_parallel_execution_config(
    max_concurrent: int = 5,
    timeout_seconds: int = 3600,
    failure_threshold: float = 0.5
) -> ParallelExecutionConfig:
    """Create parallel execution configuration"""

    return ParallelExecutionConfig(
        max_concurrent_tasks=max_concurrent,
        task_timeout_seconds=timeout_seconds,
        failure_threshold=failure_threshold,
        enable_early_termination=True,
        resource_balancing=True
    )


async def execute_task_batches(
    task_batches: List[List[AgentTask]],
    agent_coordinator,
    workflow_state: WorkflowState,
    batch_config: Optional[ParallelExecutionConfig] = None
) -> List[ExecutionResult]:
    """Execute multiple batches of tasks in sequence, each batch in parallel"""

    config = batch_config or ParallelExecutionConfig()
    results = []

    for i, batch in enumerate(task_batches):
        logger.info(f"Executing batch {i + 1}/{len(task_batches)} with {len(batch)} tasks")

        engine = ParallelExecutionEngine(config)
        batch_result = await engine.execute_parallel_workflow(
            batch,
            workflow_state,
            agent_coordinator
        )

        results.append(batch_result)

        # Stop if batch failed and early termination is enabled
        if not batch_result.success and config.enable_early_termination:
            logger.warning(f"Stopping batch execution due to failure in batch {i + 1}")
            break

    return results