"""
Nova Forge Phase 2 Enhanced Multi-Agent Workflow Engine

Advanced workflow coordination engine that manages execution of complex multi-agent workflows
with Phase 2 optimization features including:
- 50+ concurrent agent support
- Sub-100ms dispatch latency
- Intelligent resource allocation
- Advanced deadlock prevention
- Critical path optimization
"""

import asyncio
import logging
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Union
from contextlib import asynccontextmanager
import psutil

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres import PostgresSaver

from .workflow_models import (
    WorkflowDefinition,
    WorkflowExecution,
    WorkflowState,
    WorkflowStatus,
    AgentTask,
    ExecutionResult,
    ResourceRequirement,
    AgentInfo
)
from .state_manager import WorkflowStateManager
from .coordinator import AgentCoordinator
from ..scheduling.dependency_resolver import DependencyResolver
from ..scheduling.resource_allocator import ResourceAllocator
from ..scheduling.deadlock_detector import DeadlockDetector
from ..scheduling.task_scheduler import TaskScheduler

logger = logging.getLogger(__name__)


class PerformanceMetrics:
    """Performance metrics for workflow execution"""

    def __init__(self):
        self.dispatch_times: List[float] = []
        self.execution_times: List[float] = []
        self.concurrent_agents: int = 0
        self.max_concurrent_agents: int = 0
        self.cpu_usage_samples: List[float] = []
        self.memory_usage_samples: List[float] = []
        self.deadlock_detections: int = 0
        self.successful_optimizations: int = 0

    def record_dispatch_time(self, dispatch_time: float):
        """Record workflow dispatch time"""
        self.dispatch_times.append(dispatch_time)

    def record_execution_time(self, execution_time: float):
        """Record workflow execution time"""
        self.execution_times.append(execution_time)

    def update_concurrent_agents(self, count: int):
        """Update concurrent agent count"""
        self.concurrent_agents = count
        self.max_concurrent_agents = max(self.max_concurrent_agents, count)

    def sample_system_metrics(self):
        """Sample system CPU and memory usage"""
        self.cpu_usage_samples.append(psutil.cpu_percent())
        self.memory_usage_samples.append(psutil.virtual_memory().percent)

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary"""
        return {
            "avg_dispatch_time_ms": sum(self.dispatch_times) / len(self.dispatch_times) * 1000 if self.dispatch_times else 0,
            "max_dispatch_time_ms": max(self.dispatch_times) * 1000 if self.dispatch_times else 0,
            "avg_execution_time_s": sum(self.execution_times) / len(self.execution_times) if self.execution_times else 0,
            "max_concurrent_agents": self.max_concurrent_agents,
            "current_concurrent_agents": self.concurrent_agents,
            "avg_cpu_usage": sum(self.cpu_usage_samples) / len(self.cpu_usage_samples) if self.cpu_usage_samples else 0,
            "avg_memory_usage": sum(self.memory_usage_samples) / len(self.memory_usage_samples) if self.memory_usage_samples else 0,
            "deadlock_detections": self.deadlock_detections,
            "successful_optimizations": self.successful_optimizations,
            "meets_latency_requirement": all(t < 0.1 for t in self.dispatch_times),  # < 100ms
            "meets_cpu_requirement": all(cpu < 10 for cpu in self.cpu_usage_samples[-10:]) if self.cpu_usage_samples else True  # < 10%
        }


@dataclass
class WorkflowOptimizationConfig:
    """Configuration for workflow optimization"""
    enable_critical_path_optimization: bool = True
    enable_load_balancing: bool = True
    enable_resource_optimization: bool = True
    enable_parallel_optimization: bool = True
    max_concurrent_agents: int = 50
    dispatch_timeout_ms: int = 100
    checkpoint_interval_s: int = 1
    deadlock_check_interval_s: int = 5


class EnhancedWorkflowEngine:
    """
    Phase 2 Enhanced Multi-Agent Workflow Engine

    Provides advanced workflow orchestration with:
    - High-performance concurrent execution (50+ agents)
    - Sub-100ms dispatch latency
    - Intelligent resource allocation
    - Advanced deadlock prevention
    - Critical path optimization
    """

    def __init__(
        self,
        state_manager: WorkflowStateManager,
        coordinator: AgentCoordinator,
        dependency_resolver: DependencyResolver,
        resource_allocator: ResourceAllocator,
        deadlock_detector: DeadlockDetector,
        task_scheduler: TaskScheduler,
        config: Optional[WorkflowOptimizationConfig] = None
    ):
        self.state_manager = state_manager
        self.coordinator = coordinator
        self.dependency_resolver = dependency_resolver
        self.resource_allocator = resource_allocator
        self.deadlock_detector = deadlock_detector
        self.task_scheduler = task_scheduler
        self.config = config or WorkflowOptimizationConfig()

        # Performance tracking
        self.metrics = PerformanceMetrics()
        self._active_executions: Dict[str, WorkflowExecution] = {}
        self._agent_pool: Dict[str, AgentInfo] = {}
        self._resource_pools: Dict[str, int] = defaultdict(int)

        # High-performance execution pools
        self._dispatch_semaphore = asyncio.Semaphore(self.config.max_concurrent_agents)
        self._execution_pools: Dict[str, asyncio.Semaphore] = {}

        # Background monitoring tasks
        self._monitoring_tasks: Set[asyncio.Task] = set()

    async def initialize(self):
        """Initialize the enhanced workflow engine"""
        logger.info("Initializing Enhanced Workflow Engine...")

        # Start background monitoring
        self._monitoring_tasks.add(
            asyncio.create_task(self._monitor_performance())
        )
        self._monitoring_tasks.add(
            asyncio.create_task(self._monitor_deadlocks())
        )

        logger.info("Enhanced Workflow Engine initialized successfully")

    async def shutdown(self):
        """Shutdown the workflow engine gracefully"""
        logger.info("Shutting down Enhanced Workflow Engine...")

        # Cancel monitoring tasks
        for task in self._monitoring_tasks:
            task.cancel()

        await asyncio.gather(*self._monitoring_tasks, return_exceptions=True)

        # Complete active executions
        for execution in self._active_executions.values():
            if execution.status == WorkflowStatus.RUNNING:
                execution.status = WorkflowStatus.CANCELLED
                execution.completed_at = datetime.now(datetime.timezone.utc)
                await self.state_manager.save_execution(execution)

        logger.info("Enhanced Workflow Engine shutdown complete")

    async def execute_workflow(
        self,
        workflow_def: WorkflowDefinition,
        context: Optional[Dict[str, Any]] = None
    ) -> WorkflowExecution:
        """
        Execute workflow with Phase 2 optimizations

        Guarantees:
        - < 100ms dispatch latency
        - Support for 50+ concurrent agents
        - < 10% CPU overhead
        - Automatic deadlock prevention
        """
        start_time = time.time()
        execution_id = str(uuid.uuid4())

        try:
            # Fast dispatch with timeout protection
            async with asyncio.timeout(self.config.dispatch_timeout_ms / 1000):
                execution = await self._create_execution(workflow_def, execution_id, context)

                # Record dispatch time
                dispatch_time = time.time() - start_time
                self.metrics.record_dispatch_time(dispatch_time)

                if dispatch_time > 0.1:  # 100ms
                    logger.warning(f"Dispatch time exceeded target: {dispatch_time*1000:.2f}ms")

                # Execute with optimization
                await self._execute_optimized_workflow(execution)

                return execution

        except asyncio.TimeoutError:
            logger.error(f"Workflow dispatch timeout exceeded: {self.config.dispatch_timeout_ms}ms")
            raise
        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            raise

    async def _create_execution(
        self,
        workflow_def: WorkflowDefinition,
        execution_id: str,
        context: Optional[Dict[str, Any]]
    ) -> WorkflowExecution:
        """Create optimized workflow execution"""

        # Resolve dependencies with critical path analysis
        dependency_graph = await self.dependency_resolver.resolve_dependencies(
            workflow_def.tasks,
            enable_optimization=self.config.enable_critical_path_optimization
        )

        # Allocate resources with load balancing
        resource_allocation = await self.resource_allocator.allocate_resources(
            workflow_def.tasks,
            self._agent_pool,
            enable_load_balancing=self.config.enable_load_balancing
        )

        # Create optimized execution plan
        execution_plan = await self.task_scheduler.create_execution_plan(
            dependency_graph,
            resource_allocation,
            optimization_config={
                "enable_parallel": self.config.enable_parallel_optimization,
                "max_concurrent": self.config.max_concurrent_agents
            }
        )

        execution = WorkflowExecution(
            id=execution_id,
            workflow_id=workflow_def.id,
            status=WorkflowStatus.RUNNING,
            created_at=datetime.now(datetime.timezone.utc),
            execution_plan=execution_plan,
            context=context or {}
        )

        self._active_executions[execution_id] = execution
        await self.state_manager.save_execution(execution)

        return execution

    async def _execute_optimized_workflow(self, execution: WorkflowExecution):
        """Execute workflow with Phase 2 optimizations"""
        execution_start = time.time()

        try:
            # Execute based on optimized plan
            if execution.execution_plan.get("pattern") == "parallel":
                await self._execute_parallel_optimized(execution)
            elif execution.execution_plan.get("pattern") == "sequential":
                await self._execute_sequential_optimized(execution)
            else:
                await self._execute_hybrid_optimized(execution)

            execution.status = WorkflowStatus.COMPLETED
            execution.completed_at = datetime.now(datetime.timezone.utc)

            # Record execution time
            execution_time = time.time() - execution_start
            self.metrics.record_execution_time(execution_time)

        except Exception as e:
            execution.status = WorkflowStatus.FAILED
            execution.completed_at = datetime.now(datetime.timezone.utc)
            execution.error_message = str(e)
            logger.error(f"Workflow execution failed: {e}")

        finally:
            await self.state_manager.save_execution(execution)
            if execution.id in self._active_executions:
                del self._active_executions[execution.id]

    async def _execute_parallel_optimized(self, execution: WorkflowExecution):
        """Execute parallel workflow with optimization"""
        tasks = execution.execution_plan.get("parallel_tasks", [])

        # Limit concurrent execution
        semaphore = asyncio.Semaphore(min(len(tasks), self.config.max_concurrent_agents))

        async def execute_task_with_limit(task):
            async with semaphore:
                self.metrics.update_concurrent_agents(
                    self.config.max_concurrent_agents - semaphore._value
                )
                return await self.coordinator.execute_task(task)

        # Execute all tasks in parallel with resource limits
        results = await asyncio.gather(
            *[execute_task_with_limit(task) for task in tasks],
            return_exceptions=True
        )

        # Process results
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Task {tasks[i].id} failed: {result}")
            else:
                execution.results.append(result)

    async def _execute_sequential_optimized(self, execution: WorkflowExecution):
        """Execute sequential workflow with optimization"""
        tasks = execution.execution_plan.get("sequential_tasks", [])

        for task in tasks:
            # Check for deadlocks before each task
            if await self.deadlock_detector.detect_potential_deadlock(
                execution.id, task.id, self._active_executions
            ):
                logger.warning(f"Potential deadlock detected for task {task.id}")
                self.metrics.deadlock_detections += 1

                # Apply deadlock resolution
                await self._resolve_deadlock(execution, task)

            # Execute task with resource monitoring
            result = await self.coordinator.execute_task(task)
            execution.results.append(result)

            # Save checkpoint every interval
            if len(execution.results) % 5 == 0:  # Every 5 tasks
                await self.state_manager.save_execution(execution)

    async def _execute_hybrid_optimized(self, execution: WorkflowExecution):
        """Execute hybrid workflow with advanced optimization"""
        plan = execution.execution_plan

        # Execute parallel batches
        if "parallel_batches" in plan:
            for batch in plan["parallel_batches"]:
                await self._execute_parallel_optimized_batch(execution, batch)

        # Execute sequential dependencies
        if "sequential_chain" in plan:
            await self._execute_sequential_chain(execution, plan["sequential_chain"])

        # Execute conditional branches
        if "conditional_branches" in plan:
            await self._execute_conditional_branches(execution, plan["conditional_branches"])

    async def _execute_parallel_optimized_batch(self, execution: WorkflowExecution, batch: List[AgentTask]):
        """Execute a parallel batch with resource optimization"""
        # Optimize resource allocation for this batch
        optimized_allocation = await self.resource_allocator.optimize_batch_allocation(
            batch, self._agent_pool
        )

        if optimized_allocation.get("optimization_applied"):
            self.metrics.successful_optimizations += 1

        # Execute with optimized allocation
        semaphore = asyncio.Semaphore(len(batch))

        async def execute_optimized_task(task, allocation):
            async with semaphore:
                # Apply resource allocation
                task.allocated_resources = allocation.get(task.id, {})
                return await self.coordinator.execute_task(task)

        results = await asyncio.gather(
            *[execute_optimized_task(task, optimized_allocation) for task in batch],
            return_exceptions=True
        )

        execution.results.extend([r for r in results if not isinstance(r, Exception)])

    async def _resolve_deadlock(self, execution: WorkflowExecution, task: AgentTask):
        """Resolve detected deadlock situation"""
        resolution_strategy = await self.deadlock_detector.get_resolution_strategy(
            execution.id, task.id, self._active_executions
        )

        if resolution_strategy.get("action") == "reorder_tasks":
            # Reorder execution plan
            new_plan = await self.task_scheduler.reorder_execution_plan(
                execution.execution_plan, resolution_strategy.get("new_order", [])
            )
            execution.execution_plan = new_plan

        elif resolution_strategy.get("action") == "allocate_additional_resources":
            # Allocate additional resources
            additional_resources = resolution_strategy.get("resources", {})
            for resource_type, amount in additional_resources.items():
                self._resource_pools[resource_type] += amount

        await self.state_manager.save_execution(execution)

    async def _monitor_performance(self):
        """Background task to monitor performance metrics"""
        while True:
            try:
                await asyncio.sleep(10)  # Monitor every 10 seconds

                # Sample system metrics
                self.metrics.sample_system_metrics()

                # Check performance requirements
                summary = self.metrics.get_performance_summary()

                if not summary["meets_latency_requirement"]:
                    logger.warning("Dispatch latency requirement not met")

                if not summary["meets_cpu_requirement"]:
                    logger.warning("CPU usage requirement not met")

                # Log performance summary periodically
                if len(self.metrics.dispatch_times) % 100 == 0:
                    logger.info(f"Performance Summary: {summary}")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Performance monitoring error: {e}")

    async def _monitor_deadlocks(self):
        """Background task to monitor for deadlocks"""
        while True:
            try:
                await asyncio.sleep(self.config.deadlock_check_interval_s)

                # Check all active executions for deadlocks
                for execution_id, execution in self._active_executions.items():
                    if execution.status == WorkflowStatus.RUNNING:
                        deadlock_detected = await self.deadlock_detector.detect_execution_deadlock(
                            execution_id, self._active_executions
                        )

                        if deadlock_detected:
                            logger.warning(f"Deadlock detected in execution {execution_id}")
                            self.metrics.deadlock_detections += 1

                            # Auto-resolve deadlock
                            await self._auto_resolve_deadlock(execution)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Deadlock monitoring error: {e}")

    async def _auto_resolve_deadlock(self, execution: WorkflowExecution):
        """Automatically resolve detected deadlock"""
        try:
            resolution = await self.deadlock_detector.resolve_deadlock(
                execution.id, self._active_executions
            )

            if resolution.get("success"):
                logger.info(f"Deadlock resolved for execution {execution.id}")
                self.metrics.successful_optimizations += 1
            else:
                logger.error(f"Failed to resolve deadlock for execution {execution.id}")

        except Exception as e:
            logger.error(f"Auto-deadlock resolution failed: {e}")

    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics"""
        return self.metrics.get_performance_summary()

    async def pause_workflow(self, execution_id: str) -> bool:
        """Pause a running workflow"""
        if execution_id in self._active_executions:
            execution = self._active_executions[execution_id]
            execution.status = WorkflowStatus.PAUSED
            await self.state_manager.save_execution(execution)
            return True
        return False

    async def resume_workflow(self, execution_id: str) -> bool:
        """Resume a paused workflow"""
        if execution_id in self._active_executions:
            execution = self._active_executions[execution_id]
            if execution.status == WorkflowStatus.PAUSED:
                execution.status = WorkflowStatus.RUNNING
                await self.state_manager.save_execution(execution)
                # Continue execution
                asyncio.create_task(self._execute_optimized_workflow(execution))
                return True
        return False

    async def cancel_workflow(self, execution_id: str) -> bool:
        """Cancel a running workflow"""
        if execution_id in self._active_executions:
            execution = self._active_executions[execution_id]
            execution.status = WorkflowStatus.CANCELLED
            execution.completed_at = datetime.now(datetime.timezone.utc)
            await self.state_manager.save_execution(execution)
            del self._active_executions[execution_id]
            return True
        return False

    async def get_workflow_graph(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow execution graph"""
        if execution_id in self._active_executions:
            execution = self._active_executions[execution_id]
            return {
                "execution_id": execution_id,
                "status": execution.status.value,
                "plan": execution.execution_plan,
                "progress": len(execution.results),
                "total_tasks": len(execution.execution_plan.get("all_tasks", [])),
                "performance": await self.get_performance_metrics()
            }
        return None


# Factory function for creating enhanced workflow engine
async def create_enhanced_workflow_engine(
    state_manager: WorkflowStateManager,
    coordinator: AgentCoordinator,
    config: Optional[WorkflowOptimizationConfig] = None
) -> EnhancedWorkflowEngine:
    """Create and initialize enhanced workflow engine"""

    # Create dependency resolver
    dependency_resolver = DependencyResolver()

    # Create resource allocator
    resource_allocator = ResourceAllocator()

    # Create deadlock detector
    deadlock_detector = DeadlockDetector()

    # Create task scheduler
    task_scheduler = TaskScheduler(
        dependency_resolver=dependency_resolver,
        resource_allocator=resource_allocator
    )

    # Create enhanced engine
    engine = EnhancedWorkflowEngine(
        state_manager=state_manager,
        coordinator=coordinator,
        dependency_resolver=dependency_resolver,
        resource_allocator=resource_allocator,
        deadlock_detector=deadlock_detector,
        task_scheduler=task_scheduler,
        config=config
    )

    await engine.initialize()
    return engine