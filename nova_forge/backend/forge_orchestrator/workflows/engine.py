"""
Nova Forge Multi-Agent Workflow Engine

Core workflow coordination engine that manages execution of complex multi-agent workflows
with LangGraph integration, state persistence, and comprehensive error handling.
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Union
from contextlib import asynccontextmanager

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres import PostgresSaver

from ..db.connection_pool import DatabasePool
from ..telemetry.tracing import trace_workflow_execution
from .workflow_models import (
    WorkflowDefinition,
    WorkflowExecution,
    WorkflowState,
    WorkflowStatus,
    AgentTask,
    ExecutionResult
)
from .state_manager import WorkflowStateManager
from .coordinator import AgentCoordinator

logger = logging.getLogger(__name__)


class ExecutionMode(Enum):
    """Workflow execution modes"""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    CONDITIONAL = "conditional"
    HYBRID = "hybrid"


@dataclass
class WorkflowContext:
    """Execution context for workflow runs"""
    workflow_id: str
    execution_id: str
    user_id: Optional[str] = None
    project_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    start_time: datetime = field(default_factory=datetime.utcnow)


@dataclass
class ExecutionConfig:
    """Configuration for workflow execution"""
    max_parallel_agents: int = 5
    timeout_seconds: int = 3600
    retry_attempts: int = 3
    checkpoint_interval: int = 10
    enable_rollback: bool = True
    enable_monitoring: bool = True


class WorkflowEngine:
    """
    Core workflow engine for coordinating multi-agent executions.

    Features:
    - LangGraph-based workflow orchestration
    - Multi-mode execution (sequential, parallel, conditional)
    - State persistence with checkpointing
    - Error handling and retry logic
    - Real-time monitoring and observability
    """

    def __init__(
        self,
        db_pool: DatabasePool,
        coordinator: AgentCoordinator,
        state_manager: WorkflowStateManager,
        config: Optional[ExecutionConfig] = None
    ):
        self.db_pool = db_pool
        self.coordinator = coordinator
        self.state_manager = state_manager
        self.config = config or ExecutionConfig()

        # Active executions tracking
        self._active_executions: Dict[str, WorkflowExecution] = {}
        self._execution_locks: Dict[str, asyncio.Lock] = {}
        self._shutdown_event = asyncio.Event()

        # LangGraph setup
        self._graph_cache: Dict[str, StateGraph] = {}
        self._checkpointer = None

        logger.info("WorkflowEngine initialized")

    async def initialize(self) -> None:
        """Initialize workflow engine components"""
        try:
            # Initialize checkpointer with PostgreSQL backend
            async with self.db_pool.get_connection() as conn:
                self._checkpointer = PostgresSaver(conn)
                await self._checkpointer.setup()

            # Initialize coordinator and state manager
            await self.coordinator.initialize()
            await self.state_manager.initialize()

            logger.info("WorkflowEngine initialization complete")

        except Exception as e:
            logger.error(f"Failed to initialize WorkflowEngine: {e}")
            raise

    async def create_workflow(
        self,
        definition: WorkflowDefinition,
        context: WorkflowContext
    ) -> WorkflowExecution:
        """Create a new workflow execution"""

        execution_id = str(uuid.uuid4())
        context.execution_id = execution_id

        execution = WorkflowExecution(
            id=execution_id,
            workflow_id=definition.id,
            context=context,
            definition=definition,
            status=WorkflowStatus.CREATED,
            created_at=datetime.now(datetime.timezone.utc)
        )

        # Store execution
        await self.state_manager.save_execution(execution)
        self._active_executions[execution_id] = execution
        self._execution_locks[execution_id] = asyncio.Lock()

        logger.info(f"Created workflow execution {execution_id} for workflow {definition.id}")
        return execution

    @trace_workflow_execution
    async def execute_workflow(
        self,
        execution: WorkflowExecution,
        initial_state: Optional[Dict[str, Any]] = None
    ) -> ExecutionResult:
        """Execute a workflow with full orchestration"""

        execution_id = execution.id
        async with self._execution_locks.get(execution_id, asyncio.Lock()):
            try:
                # Update status to running
                execution.status = WorkflowStatus.RUNNING
                execution.started_at = datetime.now(datetime.timezone.utc)
                await self.state_manager.save_execution(execution)

                # Build LangGraph workflow
                graph = await self._build_workflow_graph(execution.definition)

                # Prepare initial state
                workflow_state = initial_state or {}
                workflow_state.update({
                    "execution_id": execution_id,
                    "workflow_id": execution.workflow_id,
                    "context": execution.context,
                    "agents_available": await self.coordinator.get_available_agents(),
                    "tasks_completed": [],
                    "errors": []
                })

                # Execute with checkpointing
                config = {
                    "configurable": {
                        "thread_id": execution_id,
                        "checkpoint_ns": f"workflow_{execution.workflow_id}"
                    }
                }

                final_state = None
                async for chunk in graph.astream(
                    workflow_state,
                    config=config,
                    stream_mode="values"
                ):
                    final_state = chunk
                    # Checkpoint progress
                    await self._checkpoint_progress(execution, chunk)

                # Process results
                result = await self._process_execution_result(execution, final_state)

                # Update final status
                execution.status = WorkflowStatus.COMPLETED if result.success else WorkflowStatus.FAILED
                execution.completed_at = datetime.now(datetime.timezone.utc)
                execution.result = result

                await self.state_manager.save_execution(execution)

                logger.info(f"Workflow execution {execution_id} completed with status: {execution.status}")
                return result

            except asyncio.TimeoutError:
                execution.status = WorkflowStatus.TIMEOUT
                logger.error(f"Workflow execution {execution_id} timed out")
                raise

            except Exception as e:
                execution.status = WorkflowStatus.FAILED
                execution.error_message = str(e)
                logger.error(f"Workflow execution {execution_id} failed: {e}")
                raise

            finally:
                execution.completed_at = execution.completed_at or datetime.now(datetime.timezone.utc)
                await self.state_manager.save_execution(execution)

                # Cleanup
                if execution_id in self._active_executions:
                    del self._active_executions[execution_id]
                if execution_id in self._execution_locks:
                    del self._execution_locks[execution_id]

    async def _build_workflow_graph(self, definition: WorkflowDefinition) -> StateGraph:
        """Build LangGraph workflow from definition"""

        graph_key = f"{definition.id}_{definition.version}"
        if graph_key in self._graph_cache:
            return self._graph_cache[graph_key]

        # Create state graph
        workflow = StateGraph(WorkflowState)

        # Add workflow nodes based on execution mode
        if definition.execution_mode == ExecutionMode.SEQUENTIAL:
            await self._build_sequential_graph(workflow, definition)
        elif definition.execution_mode == ExecutionMode.PARALLEL:
            await self._build_parallel_graph(workflow, definition)
        elif definition.execution_mode == ExecutionMode.CONDITIONAL:
            await self._build_conditional_graph(workflow, definition)
        else:
            await self._build_hybrid_graph(workflow, definition)

        # Add error handling and retry logic
        workflow.add_node("error_handler", self._handle_execution_error)
        workflow.add_node("retry_handler", self._handle_retry)

        # Set entry and exit points
        workflow.set_entry_point("workflow_start")
        workflow.set_finish_point("workflow_end")

        # Compile with checkpointer
        compiled_graph = workflow.compile(checkpointer=self._checkpointer)

        # Cache the compiled graph
        self._graph_cache[graph_key] = compiled_graph

        return compiled_graph

    async def _build_sequential_graph(self, workflow: StateGraph, definition: WorkflowDefinition) -> None:
        """Build sequential execution graph"""

        workflow.add_node("workflow_start", self._start_workflow)

        prev_node = "workflow_start"
        for i, task in enumerate(definition.tasks):
            node_name = f"task_{i}_{task.id}"
            workflow.add_node(node_name, self._create_task_executor(task))
            workflow.add_edge(prev_node, node_name)
            prev_node = node_name

        workflow.add_node("workflow_end", self._end_workflow)
        workflow.add_edge(prev_node, "workflow_end")

    async def _build_parallel_graph(self, workflow: StateGraph, definition: WorkflowDefinition) -> None:
        """Build parallel execution graph"""

        workflow.add_node("workflow_start", self._start_workflow)
        workflow.add_node("parallel_coordinator", self._coordinate_parallel_execution)
        workflow.add_node("parallel_aggregator", self._aggregate_parallel_results)
        workflow.add_node("workflow_end", self._end_workflow)

        workflow.add_edge("workflow_start", "parallel_coordinator")
        workflow.add_edge("parallel_coordinator", "parallel_aggregator")
        workflow.add_edge("parallel_aggregator", "workflow_end")

        # Add parallel task nodes
        for i, task in enumerate(definition.tasks):
            node_name = f"parallel_task_{i}_{task.id}"
            workflow.add_node(node_name, self._create_task_executor(task))

    async def _build_conditional_graph(self, workflow: StateGraph, definition: WorkflowDefinition) -> None:
        """Build conditional execution graph"""

        workflow.add_node("workflow_start", self._start_workflow)
        workflow.add_node("condition_evaluator", self._evaluate_conditions)

        # Add conditional branches
        for condition_group in definition.condition_groups:
            branch_name = f"branch_{condition_group.id}"
            workflow.add_node(branch_name, self._create_conditional_executor(condition_group))
            workflow.add_conditional_edges(
                "condition_evaluator",
                self._route_conditional_execution,
                {condition_group.condition: branch_name}
            )

        workflow.add_node("workflow_end", self._end_workflow)

    async def _build_hybrid_graph(self, workflow: StateGraph, definition: WorkflowDefinition) -> None:
        """Build hybrid execution graph combining multiple patterns"""

        workflow.add_node("workflow_start", self._start_workflow)
        workflow.add_node("hybrid_coordinator", self._coordinate_hybrid_execution)

        # Group tasks by execution pattern
        sequential_tasks = [task for task in definition.tasks if task.execution_mode == "sequential"]
        parallel_tasks = [task for task in definition.tasks if task.execution_mode == "parallel"]
        conditional_tasks = [task for task in definition.tasks if task.execution_mode == "conditional"]

        # Add nodes for different execution patterns
        if sequential_tasks:
            workflow.add_node("sequential_block", self._execute_sequential_block)
        if parallel_tasks:
            workflow.add_node("parallel_block", self._execute_parallel_block)
        if conditional_tasks:
            workflow.add_node("conditional_block", self._execute_conditional_block)

        # Add aggregator and end nodes
        workflow.add_node("results_aggregator", self._aggregate_hybrid_results)
        workflow.add_node("workflow_end", self._end_workflow)

        # Set up routing logic
        workflow.add_edge("workflow_start", "hybrid_coordinator")
        workflow.add_conditional_edges(
            "hybrid_coordinator",
            self._route_hybrid_execution,
            {
                "sequential": "sequential_block" if sequential_tasks else "results_aggregator",
                "parallel": "parallel_block" if parallel_tasks else "results_aggregator",
                "conditional": "conditional_block" if conditional_tasks else "results_aggregator",
                "aggregator": "results_aggregator"
            }
        )

        # Connect execution blocks to aggregator
        for block in ["sequential_block", "parallel_block", "conditional_block"]:
            if block in [node for node in workflow.nodes]:
                workflow.add_edge(block, "results_aggregator")

        workflow.add_edge("results_aggregator", "workflow_end")

    def _create_task_executor(self, task: AgentTask) -> Callable:
        """Create task executor function for a specific task"""

        async def execute_task(state: WorkflowState) -> WorkflowState:
            try:
                # Get appropriate agent for task
                agent = await self.coordinator.assign_agent(task)

                if not agent:
                    raise ValueError(f"No available agent for task {task.id}")

                # Execute task
                result = await self.coordinator.execute_task(agent, task, state)

                # Update state
                state.tasks_completed.append(task.id)
                state.results[task.id] = result

                logger.info(f"Task {task.id} completed successfully")
                return state

            except Exception as e:
                logger.error(f"Task {task.id} failed: {e}")
                state.errors.append({
                    "task_id": task.id,
                    "error": str(e),
                    "timestamp": datetime.now(datetime.timezone.utc).isoformat()
                })
                raise

        return execute_task

    def _create_conditional_executor(self, condition_group) -> Callable:
        """Create conditional executor for condition groups"""

        async def execute_conditional(state: WorkflowState) -> WorkflowState:
            try:
                # Evaluate condition
                condition_result = await self._evaluate_condition(condition_group.condition, state)

                # Find matching branch
                selected_branch = None
                for branch in condition_group.branches:
                    if await self._evaluate_condition(branch.condition, state):
                        selected_branch = branch
                        break

                # Use default branch if no match
                if not selected_branch and condition_group.default_branch:
                    selected_branch = condition_group.default_branch

                if selected_branch:
                    # Execute tasks in selected branch
                    for task in selected_branch.tasks:
                        agent = await self.coordinator.assign_agent(task)
                        if agent:
                            result = await self.coordinator.execute_task(agent, task, state)
                            state.tasks_completed.append(task.id)
                            state.results[task.id] = result
                        else:
                            logger.warning(f"No agent available for conditional task {task.id}")

                return state

            except Exception as e:
                logger.error(f"Conditional execution failed: {e}")
                state.errors.append({
                    "condition_group_id": condition_group.id,
                    "error": str(e),
                    "timestamp": datetime.now(datetime.timezone.utc).isoformat()
                })
                raise

        return execute_conditional

    async def _start_workflow(self, state: WorkflowState) -> WorkflowState:
        """Initialize workflow execution"""
        state.status = WorkflowStatus.RUNNING
        state.started_at = datetime.now(datetime.timezone.utc)
        logger.info(f"Starting workflow execution {state.execution_id}")
        return state

    async def _end_workflow(self, state: WorkflowState) -> WorkflowState:
        """Finalize workflow execution"""
        state.status = WorkflowStatus.COMPLETED
        state.completed_at = datetime.now(datetime.timezone.utc)
        logger.info(f"Completed workflow execution {state.execution_id}")
        return state

    async def _coordinate_parallel_execution(self, state: WorkflowState) -> WorkflowState:
        """Coordinate parallel task execution"""
        try:
            # Get all parallel tasks for current workflow
            parallel_tasks = [task for task in state.pending_tasks if task.execution_mode == "parallel"]

            if not parallel_tasks:
                return state

            # Create semaphore to limit concurrent executions
            semaphore = asyncio.Semaphore(self.config.max_parallel_agents)

            async def execute_parallel_task(task: AgentTask):
                async with semaphore:
                    try:
                        agent = await self.coordinator.assign_agent(task)
                        if agent:
                            result = await self.coordinator.execute_task(agent, task, state)
                            return task.id, result, None
                        else:
                            return task.id, None, "No agent available"
                    except Exception as e:
                        return task.id, None, str(e)

            # Execute all tasks in parallel
            task_results = await asyncio.gather(
                *[execute_parallel_task(task) for task in parallel_tasks],
                return_exceptions=True
            )

            # Process results
            for task_id, result, error in task_results:
                if error:
                    state.errors.append({
                        "task_id": task_id,
                        "error": error,
                        "timestamp": datetime.now(datetime.timezone.utc).isoformat()
                    })
                else:
                    state.tasks_completed.append(task_id)
                    state.results[task_id] = result

            return state

        except Exception as e:
            logger.error(f"Parallel coordination failed: {e}")
            state.errors.append({
                "component": "parallel_coordinator",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    async def _aggregate_parallel_results(self, state: WorkflowState) -> WorkflowState:
        """Aggregate results from parallel execution"""
        try:
            # Aggregate all parallel execution results
            parallel_results = {}
            total_tasks = 0
            successful_tasks = 0

            for task_id, result in state.results.items():
                if task_id.startswith("parallel_"):
                    parallel_results[task_id] = result
                    total_tasks += 1
                    if result and result.get("success", False):
                        successful_tasks += 1

            # Update aggregated metrics
            state.metadata["parallel_execution"] = {
                "total_tasks": total_tasks,
                "successful_tasks": successful_tasks,
                "failure_rate": (total_tasks - successful_tasks) / total_tasks if total_tasks > 0 else 0,
                "results": parallel_results,
                "aggregated_at": datetime.now(datetime.timezone.utc).isoformat()
            }

            logger.info(f"Aggregated {total_tasks} parallel tasks, {successful_tasks} successful")
            return state

        except Exception as e:
            logger.error(f"Result aggregation failed: {e}")
            state.errors.append({
                "component": "result_aggregator",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    async def _evaluate_conditions(self, state: WorkflowState) -> WorkflowState:
        """Evaluate conditional routing"""
        try:
            # Evaluate all conditions in the workflow
            condition_results = {}

            for condition_group in state.condition_groups:
                for branch in condition_group.branches:
                    condition_result = await self._evaluate_condition(branch.condition, state)
                    condition_results[branch.id] = condition_result

                    # Store evaluation result in state
                    state.metadata.setdefault("condition_evaluations", {})
                    state.metadata["condition_evaluations"][branch.id] = {
                        "result": condition_result,
                        "evaluated_at": datetime.now(datetime.timezone.utc).isoformat(),
                        "condition": branch.condition
                    }

            logger.info(f"Evaluated {len(condition_results)} conditions")
            return state

        except Exception as e:
            logger.error(f"Condition evaluation failed: {e}")
            state.errors.append({
                "component": "condition_evaluator",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    async def _route_conditional_execution(self, state: WorkflowState) -> str:
        """Route execution based on conditions"""
        try:
            # Check current execution phase
            current_phase = state.metadata.get("execution_phase", "start")

            if current_phase == "start":
                # Determine which execution pattern to start with
                if state.pending_tasks:
                    sequential_tasks = [t for t in state.pending_tasks if t.execution_mode == "sequential"]
                    parallel_tasks = [t for t in state.pending_tasks if t.execution_mode == "parallel"]
                    conditional_tasks = [t for t in state.pending_tasks if t.execution_mode == "conditional"]

                    # Priority order: sequential -> parallel -> conditional
                    if sequential_tasks:
                        state.metadata["execution_phase"] = "sequential"
                        return "sequential"
                    elif parallel_tasks:
                        state.metadata["execution_phase"] = "parallel"
                        return "parallel"
                    elif conditional_tasks:
                        state.metadata["execution_phase"] = "conditional"
                        return "conditional"

                return "aggregator"

            elif current_phase in ["sequential", "parallel", "conditional"]:
                # Move to aggregation after completing a phase
                state.metadata["execution_phase"] = "aggregation"
                return "aggregator"

            else:
                # Default to aggregation
                return "aggregator"

        except Exception as e:
            logger.error(f"Conditional routing failed: {e}")
            return "aggregator"

    async def _handle_execution_error(self, state: WorkflowState) -> WorkflowState:
        """Handle execution errors"""
        try:
            # Analyze current errors
            error_count = len(state.errors)
            recent_errors = [e for e in state.errors if
                           datetime.fromisoformat(e["timestamp"]) > datetime.now(datetime.timezone.utc) - timedelta(minutes=5)]

            logger.warning(f"Handling {error_count} total errors, {len(recent_errors)} recent")

            # Determine error handling strategy
            if error_count > self.config.retry_attempts:
                # Too many errors, mark workflow as failed
                state.status = WorkflowStatus.FAILED
                state.metadata["error_handling"] = {
                    "action": "workflow_failed",
                    "reason": "max_errors_exceeded",
                    "error_count": error_count,
                    "handled_at": datetime.now(datetime.timezone.utc).isoformat()
                }
            elif len(recent_errors) > 3:
                # Too many recent errors, pause for investigation
                state.status = WorkflowStatus.PAUSED
                state.metadata["error_handling"] = {
                    "action": "workflow_paused",
                    "reason": "high_error_rate",
                    "recent_errors": len(recent_errors),
                    "handled_at": datetime.now(datetime.timezone.utc).isoformat()
                }
            else:
                # Attempt recovery
                await self._attempt_error_recovery(state)

            return state

        except Exception as e:
            logger.error(f"Error handling failed: {e}")
            state.status = WorkflowStatus.FAILED
            return state

    async def _handle_retry(self, state: WorkflowState) -> WorkflowState:
        """Handle retry logic"""
        try:
            # Get failed tasks that can be retried
            failed_tasks = state.metadata.get("failed_tasks", [])
            retryable_tasks = []

            for task_id in failed_tasks:
                retry_count = state.metadata.get("retry_counts", {}).get(task_id, 0)
                if retry_count < self.config.retry_attempts:
                    retryable_tasks.append(task_id)

            if retryable_tasks:
                logger.info(f"Retrying {len(retryable_tasks)} failed tasks")

                # Implement exponential backoff
                for task_id in retryable_tasks:
                    retry_count = state.metadata.get("retry_counts", {}).get(task_id, 0)
                    backoff_delay = min(2 ** retry_count, 60)  # Max 60 seconds

                    await asyncio.sleep(backoff_delay)

                    # Update retry count
                    state.metadata.setdefault("retry_counts", {})[task_id] = retry_count + 1

                    # Add task back to pending
                    state.metadata.setdefault("retry_queue", []).append({
                        "task_id": task_id,
                        "retry_attempt": retry_count + 1,
                        "scheduled_at": datetime.now(datetime.timezone.utc).isoformat()
                    })

                # Update state metadata
                state.metadata["retry_handling"] = {
                    "retried_tasks": len(retryable_tasks),
                    "total_retries": sum(state.metadata.get("retry_counts", {}).values()),
                    "handled_at": datetime.now(datetime.timezone.utc).isoformat()
                }

            return state

        except Exception as e:
            logger.error(f"Retry handling failed: {e}")
            state.errors.append({
                "component": "retry_handler",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    async def _checkpoint_progress(self, execution: WorkflowExecution, state: Dict[str, Any]) -> None:
        """Save execution checkpoint"""
        try:
            checkpoint_data = {
                "execution_id": execution.id,
                "state": state,
                "timestamp": datetime.now(datetime.timezone.utc),
                "step_count": len(state.get("tasks_completed", []))
            }

            await self.state_manager.save_checkpoint(execution.id, checkpoint_data)

        except Exception as e:
            logger.warning(f"Failed to save checkpoint for execution {execution.id}: {e}")

    async def _process_execution_result(
        self,
        execution: WorkflowExecution,
        final_state: Dict[str, Any]
    ) -> ExecutionResult:
        """Process and format execution results"""

        success = final_state.get("status") == WorkflowStatus.COMPLETED
        errors = final_state.get("errors", [])

        result = ExecutionResult(
            execution_id=execution.id,
            success=success,
            results=final_state.get("results", {}),
            errors=errors,
            duration_seconds=(
                (execution.completed_at or datetime.now(datetime.timezone.utc)) - execution.started_at
            ).total_seconds() if execution.started_at else 0,
            metadata=final_state.get("metadata", {})
        )

        return result

    async def pause_execution(self, execution_id: str) -> bool:
        """Pause a running workflow execution"""
        if execution_id in self._active_executions:
            execution = self._active_executions[execution_id]
            execution.status = WorkflowStatus.PAUSED
            await self.state_manager.save_execution(execution)
            logger.info(f"Paused workflow execution {execution_id}")
            return True
        return False

    async def resume_execution(self, execution_id: str) -> bool:
        """Resume a paused workflow execution"""
        execution = await self.state_manager.get_execution(execution_id)
        if execution and execution.status == WorkflowStatus.PAUSED:
            execution.status = WorkflowStatus.RUNNING
            await self.state_manager.save_execution(execution)
            logger.info(f"Resumed workflow execution {execution_id}")
            return True
        return False

    async def cancel_execution(self, execution_id: str) -> bool:
        """Cancel a workflow execution"""
        if execution_id in self._active_executions:
            execution = self._active_executions[execution_id]
            execution.status = WorkflowStatus.CANCELLED
            execution.completed_at = datetime.now(datetime.timezone.utc)
            await self.state_manager.save_execution(execution)
            logger.info(f"Cancelled workflow execution {execution_id}")
            return True
        return False

    async def get_execution_status(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get current execution status"""
        return await self.state_manager.get_execution(execution_id)

    async def list_active_executions(self) -> List[WorkflowExecution]:
        """List all active workflow executions"""
        return list(self._active_executions.values())

    async def shutdown(self) -> None:
        """Gracefully shutdown the workflow engine"""
        logger.info("Shutting down WorkflowEngine...")

        self._shutdown_event.set()

        # Wait for active executions to complete or timeout
        if self._active_executions:
            logger.info(f"Waiting for {len(self._active_executions)} active executions to complete...")
            await asyncio.sleep(5)  # Grace period

        # Cancel remaining executions
        for execution_id in list(self._active_executions.keys()):
            await self.cancel_execution(execution_id)

        # Cleanup
        self._graph_cache.clear()
        self._active_executions.clear()
        self._execution_locks.clear()

        logger.info("WorkflowEngine shutdown complete")

    # Helper methods for workflow execution

    async def _evaluate_condition(self, condition: str, state: WorkflowState) -> bool:
        """Evaluate a single condition against workflow state"""
        try:
            # Simple condition evaluation - can be extended for complex expressions
            if not condition:
                return True

            # Support basic conditions like "task_count > 5" or "error_rate < 0.1"
            if ">" in condition:
                left, right = condition.split(">")
                left_val = self._extract_state_value(left.strip(), state)
                right_val = float(right.strip())
                return float(left_val) > right_val
            elif "<" in condition:
                left, right = condition.split("<")
                left_val = self._extract_state_value(left.strip(), state)
                right_val = float(right.strip())
                return float(left_val) < right_val
            elif "==" in condition:
                left, right = condition.split("==")
                left_val = self._extract_state_value(left.strip(), state)
                right_val = right.strip().strip('"\'')
                return str(left_val) == right_val
            else:
                # Default to true for simple string conditions
                return True

        except Exception as e:
            logger.warning(f"Condition evaluation failed for '{condition}': {e}")
            return False

    def _extract_state_value(self, key: str, state: WorkflowState) -> Any:
        """Extract value from workflow state by key"""
        try:
            if key == "task_count":
                return len(state.tasks_completed)
            elif key == "error_count":
                return len(state.errors)
            elif key == "error_rate":
                total_tasks = len(state.tasks_completed) + len(state.errors)
                return len(state.errors) / max(total_tasks, 1)
            elif key in state.metadata:
                return state.metadata[key]
            else:
                return 0

        except Exception as e:
            logger.warning(f"Failed to extract state value for key '{key}': {e}")
            return 0

    async def _attempt_error_recovery(self, state: WorkflowState) -> None:
        """Attempt to recover from workflow errors"""
        try:
            # Identify recoverable errors
            recoverable_errors = []
            for error in state.errors:
                if self._is_recoverable_error(error):
                    recoverable_errors.append(error)

            # Attempt recovery strategies
            if recoverable_errors:
                logger.info(f"Attempting recovery for {len(recoverable_errors)} errors")

                # Clear recoverable errors
                state.errors = [e for e in state.errors if not self._is_recoverable_error(e)]

                # Reset affected tasks for retry
                affected_tasks = {e.get("task_id") for e in recoverable_errors if e.get("task_id")}
                for task_id in affected_tasks:
                    if task_id in state.tasks_completed:
                        state.tasks_completed.remove(task_id)
                    if task_id in state.results:
                        del state.results[task_id]

                # Mark for retry
                state.metadata.setdefault("failed_tasks", []).extend(affected_tasks)

        except Exception as e:
            logger.error(f"Error recovery attempt failed: {e}")

    def _is_recoverable_error(self, error: Dict[str, Any]) -> bool:
        """Determine if an error is recoverable"""
        error_msg = error.get("error", "").lower()

        # Define recoverable error patterns
        recoverable_patterns = [
            "timeout",
            "connection",
            "network",
            "temporary",
            "unavailable",
            "rate limit"
        ]

        return any(pattern in error_msg for pattern in recoverable_patterns)

    async def _coordinate_hybrid_execution(self, state: WorkflowState) -> WorkflowState:
        """Coordinate hybrid execution combining multiple patterns"""
        try:
            # Set execution phase if not set
            if "execution_phase" not in state.metadata:
                state.metadata["execution_phase"] = "start"

            logger.info(f"Coordinating hybrid execution, phase: {state.metadata['execution_phase']}")
            return state

        except Exception as e:
            logger.error(f"Hybrid coordination failed: {e}")
            state.errors.append({
                "component": "hybrid_coordinator",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    async def _route_hybrid_execution(self, state: WorkflowState) -> str:
        """Route hybrid execution to appropriate execution pattern"""
        return await self._route_conditional_execution(state)

    async def _execute_sequential_block(self, state: WorkflowState) -> WorkflowState:
        """Execute sequential tasks block"""
        try:
            sequential_tasks = [t for t in state.pending_tasks if t.execution_mode == "sequential"]

            for task in sequential_tasks:
                agent = await self.coordinator.assign_agent(task)
                if agent:
                    result = await self.coordinator.execute_task(agent, task, state)
                    state.tasks_completed.append(task.id)
                    state.results[task.id] = result

            return state

        except Exception as e:
            logger.error(f"Sequential block execution failed: {e}")
            state.errors.append({
                "component": "sequential_block",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    async def _execute_parallel_block(self, state: WorkflowState) -> WorkflowState:
        """Execute parallel tasks block"""
        return await self._coordinate_parallel_execution(state)

    async def _execute_conditional_block(self, state: WorkflowState) -> WorkflowState:
        """Execute conditional tasks block"""
        return await self._evaluate_conditions(state)

    async def _aggregate_hybrid_results(self, state: WorkflowState) -> WorkflowState:
        """Aggregate results from hybrid execution"""
        try:
            # Combine results from all execution patterns
            total_tasks = len(state.tasks_completed)
            total_errors = len(state.errors)

            state.metadata["hybrid_execution_summary"] = {
                "total_tasks_completed": total_tasks,
                "total_errors": total_errors,
                "success_rate": total_tasks / max(total_tasks + total_errors, 1),
                "aggregated_at": datetime.now(datetime.timezone.utc).isoformat()
            }

            logger.info(f"Hybrid execution completed: {total_tasks} tasks, {total_errors} errors")
            return state

        except Exception as e:
            logger.error(f"Hybrid result aggregation failed: {e}")
            state.errors.append({
                "component": "hybrid_aggregator",
                "error": str(e),
                "timestamp": datetime.now(datetime.timezone.utc).isoformat()
            })
            return state

    @asynccontextmanager
    async def workflow_context(self, execution_id: str):
        """Context manager for workflow execution"""
        try:
            yield
        finally:
            # Cleanup execution context
            if execution_id in self._active_executions:
                execution = self._active_executions[execution_id]
                if execution.status == WorkflowStatus.RUNNING:
                    execution.status = WorkflowStatus.FAILED
                    execution.completed_at = datetime.now(datetime.timezone.utc)
                    await self.state_manager.save_execution(execution)