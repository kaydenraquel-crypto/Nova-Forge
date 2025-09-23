"""
Nova Forge Intelligent Task Scheduler

Advanced task scheduling system integrating dependency resolution, resource allocation,
and deadlock prevention for optimal multi-agent workflow execution.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Callable
from collections import defaultdict, deque
import heapq

from .dependency_resolver import DependencyResolver, DependencyResolutionResult
from .resource_allocator import ResourceAllocator, AllocationStrategy
from .deadlock_detector import DeadlockDetector
from ..workflows.workflow_models import AgentTask, WorkflowDefinition, TaskResult


logger = logging.getLogger(__name__)


class SchedulingPriority(Enum):
    """Task scheduling priorities"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4
    EMERGENCY = 5


class SchedulingMode(Enum):
    """Scheduling operation modes"""
    CONSERVATIVE = "conservative"  # Prioritize resource efficiency
    AGGRESSIVE = "aggressive"     # Prioritize speed
    BALANCED = "balanced"         # Balance speed and efficiency
    ADAPTIVE = "adaptive"         # Adapt based on current conditions


class TaskState(Enum):
    """Task execution states"""
    QUEUED = "queued"
    READY = "ready"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"


@dataclass
class ScheduledTaskInfo:
    """Enhanced task information for scheduling"""
    task: AgentTask
    priority: SchedulingPriority = SchedulingPriority.NORMAL
    state: TaskState = TaskState.QUEUED
    queued_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    deadline: Optional[datetime] = None
    estimated_duration: timedelta = field(default_factory=lambda: timedelta(minutes=30))
    resource_allocations: Dict[str, str] = field(default_factory=dict)
    dependencies_satisfied: bool = False
    retry_count: int = 0
    max_retries: int = 3
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchedulingEvent:
    """Events in the scheduling system"""
    event_type: str
    task_id: str
    timestamp: datetime
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchedulingMetrics:
    """Scheduling performance metrics"""
    total_tasks_scheduled: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    average_wait_time: timedelta = timedelta()
    average_execution_time: timedelta = timedelta()
    resource_utilization: float = 0.0
    throughput_per_hour: float = 0.0
    deadline_miss_rate: float = 0.0


class IntelligentTaskScheduler:
    """
    Intelligent task scheduler integrating all scheduling components.

    Features:
    - Advanced dependency resolution with critical path optimization
    - Resource-aware scheduling with dynamic allocation
    - Deadlock detection and prevention
    - Adaptive scheduling based on system performance
    - Comprehensive monitoring and metrics
    - Real-time optimization and rebalancing
    """

    def __init__(
        self,
        dependency_resolver: Optional[DependencyResolver] = None,
        resource_allocator: Optional[ResourceAllocator] = None,
        deadlock_detector: Optional[DeadlockDetector] = None
    ):
        # Core components
        self.dependency_resolver = dependency_resolver or DependencyResolver()
        self.resource_allocator = resource_allocator or ResourceAllocator()
        self.deadlock_detector = deadlock_detector or DeadlockDetector()

        # Scheduling state
        self._task_queue: List[Tuple[float, int, ScheduledTaskInfo]] = []  # Priority queue
        self._scheduled_tasks: Dict[str, ScheduledTaskInfo] = {}
        self._running_tasks: Dict[str, ScheduledTaskInfo] = {}
        self._completed_tasks: Dict[str, ScheduledTaskInfo] = {}

        # Configuration
        self._scheduling_mode = SchedulingMode.BALANCED
        self._max_concurrent_tasks = 10
        self._scheduling_interval = 1.0  # seconds
        self._rebalancing_interval = 60.0  # seconds

        # Monitoring
        self._scheduling_events: deque = deque(maxlen=1000)
        self._metrics = SchedulingMetrics()
        self._task_counter = 0

        # Background tasks
        self._scheduler_task: Optional[asyncio.Task] = None
        self._rebalancer_task: Optional[asyncio.Task] = None
        self._monitor_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()

        # Callbacks
        self._task_callbacks: Dict[str, List[Callable]] = defaultdict(list)

    async def initialize(self) -> None:
        """Initialize the scheduler and its components"""
        try:
            # Initialize deadlock detection
            await self.deadlock_detector.start_detection()

            # Start background tasks
            self._scheduler_task = asyncio.create_task(self._scheduling_loop())
            self._rebalancer_task = asyncio.create_task(self._rebalancing_loop())
            self._monitor_task = asyncio.create_task(self._monitoring_loop())

            logger.info("Intelligent task scheduler initialized")

        except Exception as e:
            logger.error(f"Failed to initialize task scheduler: {e}")
            raise

    async def shutdown(self) -> None:
        """Gracefully shutdown the scheduler"""
        logger.info("Shutting down task scheduler...")

        self._shutdown_event.set()

        # Cancel background tasks
        for task in [self._scheduler_task, self._rebalancer_task, self._monitor_task]:
            if task:
                task.cancel()

        # Stop deadlock detection
        await self.deadlock_detector.stop_detection()

        # Wait for running tasks to complete (with timeout)
        if self._running_tasks:
            logger.info(f"Waiting for {len(self._running_tasks)} running tasks...")
            await asyncio.sleep(5)

        logger.info("Task scheduler shutdown complete")

    async def schedule_workflow(
        self,
        workflow_definition: WorkflowDefinition,
        priority: SchedulingPriority = SchedulingPriority.NORMAL
    ) -> DependencyResolutionResult:
        """Schedule an entire workflow"""

        start_time = datetime.now(datetime.timezone.utc)

        try:
            # Resolve dependencies
            resolution_result = await self.dependency_resolver.resolve_dependencies(
                workflow_definition.tasks,
                workflow_definition
            )

            # Schedule individual tasks
            for task in workflow_definition.tasks:
                await self.schedule_task(task, priority)

            # Log scheduling event
            event = SchedulingEvent(
                event_type="workflow_scheduled",
                task_id=workflow_definition.id,
                timestamp=datetime.now(datetime.timezone.utc),
                details={
                    "task_count": len(workflow_definition.tasks),
                    "execution_mode": workflow_definition.execution_mode.value,
                    "critical_path_duration": resolution_result.critical_path_duration
                }
            )
            self._scheduling_events.append(event)

            logger.info(f"Scheduled workflow {workflow_definition.id} with {len(workflow_definition.tasks)} tasks")
            return resolution_result

        except Exception as e:
            logger.error(f"Failed to schedule workflow {workflow_definition.id}: {e}")
            raise

    async def schedule_task(
        self,
        task: AgentTask,
        priority: SchedulingPriority = SchedulingPriority.NORMAL,
        deadline: Optional[datetime] = None
    ) -> str:
        """Schedule a single task"""

        # Create scheduled task info
        scheduled_task = ScheduledTaskInfo(
            task=task,
            priority=priority,
            deadline=deadline,
            estimated_duration=timedelta(minutes=task.estimated_duration_minutes or 30)
        )

        # Calculate priority score
        priority_score = await self._calculate_priority_score(scheduled_task)

        # Add to priority queue
        self._task_counter += 1
        heapq.heappush(self._task_queue, (-priority_score, self._task_counter, scheduled_task))

        # Track task
        self._scheduled_tasks[task.id] = scheduled_task

        # Log event
        event = SchedulingEvent(
            event_type="task_scheduled",
            task_id=task.id,
            timestamp=datetime.now(datetime.timezone.utc),
            details={
                "priority": priority.value,
                "priority_score": priority_score,
                "estimated_duration": task.estimated_duration_minutes
            }
        )
        self._scheduling_events.append(event)

        logger.debug(f"Scheduled task {task.id} with priority score {priority_score:.2f}")
        return task.id

    async def _calculate_priority_score(self, scheduled_task: ScheduledTaskInfo) -> float:
        """Calculate priority score for task scheduling"""

        score = float(scheduled_task.priority.value)

        # Deadline urgency
        if scheduled_task.deadline:
            time_to_deadline = (scheduled_task.deadline - datetime.now(datetime.timezone.utc)).total_seconds()
            if time_to_deadline > 0:
                urgency_factor = max(0, 1.0 - (time_to_deadline / 86400))  # Normalize to days
                score += urgency_factor * 2.0

        # Critical path contribution
        dependency_priorities = await self.dependency_resolver.calculate_priority_adjustments()
        if scheduled_task.task.id in dependency_priorities:
            score += dependency_priorities[scheduled_task.task.id]

        # Resource availability factor
        if scheduled_task.task.resource_requirements:
            resource_availability = await self._assess_resource_availability(scheduled_task.task)
            score += resource_availability

        # Wait time factor (prevent starvation)
        wait_time = (datetime.now(datetime.timezone.utc) - scheduled_task.queued_at).total_seconds()
        aging_factor = min(1.0, wait_time / 3600)  # Max 1 hour aging effect
        score += aging_factor * 0.5

        return score

    async def _assess_resource_availability(self, task: AgentTask) -> float:
        """Assess resource availability for priority calculation"""
        if not task.resource_requirements:
            return 1.0

        availability_score = 0.0
        total_requirements = len(task.resource_requirements)

        for requirement in task.resource_requirements:
            # This would integrate with resource allocator
            # For now, return a simplified score
            availability_score += 0.8

        return availability_score / total_requirements if total_requirements > 0 else 1.0

    async def _scheduling_loop(self) -> None:
        """Main scheduling loop"""
        while not self._shutdown_event.is_set():
            try:
                await self._process_scheduling_cycle()
                await asyncio.sleep(self._scheduling_interval)

            except Exception as e:
                logger.error(f"Error in scheduling loop: {e}")
                await asyncio.sleep(self._scheduling_interval)

    async def _process_scheduling_cycle(self) -> None:
        """Process one scheduling cycle"""

        # Check for ready tasks
        ready_tasks = await self._find_ready_tasks()

        # Schedule ready tasks
        for task_info in ready_tasks:
            if len(self._running_tasks) < self._max_concurrent_tasks:
                await self._launch_task(task_info)
            else:
                break  # Wait for capacity

        # Update task states
        await self._update_task_states()

        # Check for completed tasks
        await self._process_completed_tasks()

    async def _find_ready_tasks(self) -> List[ScheduledTaskInfo]:
        """Find tasks that are ready to execute"""
        ready_tasks = []

        # Get tasks ready for dependency resolution
        ready_task_ids = await self.dependency_resolver.get_ready_tasks()

        # Process priority queue
        temp_queue = []
        while self._task_queue and len(ready_tasks) < 5:  # Limit per cycle
            priority_score, counter, task_info = heapq.heappop(self._task_queue)

            if task_info.task.id in ready_task_ids and task_info.state == TaskState.QUEUED:
                # Check resource availability
                if await self._can_allocate_resources(task_info):
                    task_info.state = TaskState.READY
                    ready_tasks.append(task_info)
                else:
                    task_info.state = TaskState.BLOCKED
                    temp_queue.append((priority_score, counter, task_info))
            else:
                temp_queue.append((priority_score, counter, task_info))

        # Restore unprocessed tasks to queue
        for item in temp_queue:
            heapq.heappush(self._task_queue, item)

        return ready_tasks

    async def _can_allocate_resources(self, task_info: ScheduledTaskInfo) -> bool:
        """Check if resources can be allocated for task"""
        if not task_info.task.resource_requirements:
            return True

        try:
            # Try resource allocation (dry run)
            allocations = await self.resource_allocator.allocate_resources(
                task_info.task,
                priority=task_info.priority.value
            )

            # If successful, store allocation IDs and release for now
            if allocations:
                task_info.resource_allocations = {
                    req.resource_type: alloc.allocation_id
                    for req in task_info.task.resource_requirements
                    for alloc in [allocations.get(req.resource_type)]
                    if alloc
                }

                # Release allocations (will re-allocate when launching)
                for allocation in allocations.values():
                    await self.resource_allocator.release_resources(allocation.allocation_id)

                return True

        except Exception as e:
            logger.debug(f"Resource allocation check failed for task {task_info.task.id}: {e}")

        return False

    async def _launch_task(self, task_info: ScheduledTaskInfo) -> None:
        """Launch a task for execution"""

        try:
            # Allocate resources
            if task_info.task.resource_requirements:
                allocations = await self.resource_allocator.allocate_resources(
                    task_info.task,
                    priority=task_info.priority.value
                )
                task_info.resource_allocations = {
                    req.resource_type: alloc.allocation_id
                    for req in task_info.task.resource_requirements
                    for alloc in [allocations.get(req.resource_type)]
                    if alloc
                }

            # Update task state
            task_info.state = TaskState.RUNNING
            task_info.scheduled_at = datetime.now(datetime.timezone.utc)
            task_info.started_at = datetime.now(datetime.timezone.utc)

            # Move to running tasks
            self._running_tasks[task_info.task.id] = task_info
            if task_info.task.id in self._scheduled_tasks:
                del self._scheduled_tasks[task_info.task.id]

            # Register with deadlock detector
            for resource_req in task_info.task.resource_requirements:
                await self.deadlock_detector.acquire_resource(
                    task_info.task.id,
                    resource_req.resource_type
                )

            # Log event
            event = SchedulingEvent(
                event_type="task_launched",
                task_id=task_info.task.id,
                timestamp=datetime.now(datetime.timezone.utc),
                details={
                    "wait_time_seconds": (task_info.started_at - task_info.queued_at).total_seconds(),
                    "resource_allocations": len(task_info.resource_allocations)
                }
            )
            self._scheduling_events.append(event)

            # Simulate task execution (in real implementation, this would integrate with workflow engine)
            asyncio.create_task(self._simulate_task_execution(task_info))

            logger.info(f"Launched task {task_info.task.id}")

        except Exception as e:
            logger.error(f"Failed to launch task {task_info.task.id}: {e}")
            task_info.state = TaskState.FAILED

    async def _simulate_task_execution(self, task_info: ScheduledTaskInfo) -> None:
        """Simulate task execution (placeholder for real execution)"""
        try:
            # Simulate execution time
            execution_time = task_info.estimated_duration.total_seconds()
            await asyncio.sleep(min(execution_time / 60, 10))  # Scale down for testing

            # Mark as completed
            task_info.state = TaskState.COMPLETED
            task_info.completed_at = datetime.now(datetime.timezone.utc)

        except Exception as e:
            task_info.state = TaskState.FAILED
            logger.error(f"Task execution failed: {e}")

    async def _update_task_states(self) -> None:
        """Update states of running tasks"""
        # This would integrate with the actual execution system
        # For now, rely on simulation
        pass

    async def _process_completed_tasks(self) -> None:
        """Process completed and failed tasks"""
        completed_task_ids = []

        for task_id, task_info in list(self._running_tasks.items()):
            if task_info.state in [TaskState.COMPLETED, TaskState.FAILED]:
                # Release resources
                for allocation_id in task_info.resource_allocations.values():
                    await self.resource_allocator.release_resources(allocation_id)

                # Update dependency resolver
                if task_info.state == TaskState.COMPLETED:
                    await self.dependency_resolver.mark_task_completed(task_id)

                # Release from deadlock detector
                for resource_req in task_info.task.resource_requirements:
                    await self.deadlock_detector.release_resource(
                        resource_req.resource_type,
                        task_id
                    )

                # Move to completed
                self._completed_tasks[task_id] = task_info
                del self._running_tasks[task_id]

                # Update metrics
                await self._update_metrics(task_info)

                # Log event
                event = SchedulingEvent(
                    event_type="task_completed" if task_info.state == TaskState.COMPLETED else "task_failed",
                    task_id=task_id,
                    timestamp=datetime.now(datetime.timezone.utc),
                    details={
                        "execution_time_seconds": (task_info.completed_at - task_info.started_at).total_seconds() if task_info.started_at and task_info.completed_at else 0,
                        "wait_time_seconds": (task_info.started_at - task_info.queued_at).total_seconds() if task_info.started_at else 0
                    }
                )
                self._scheduling_events.append(event)

                completed_task_ids.append(task_id)

        if completed_task_ids:
            logger.debug(f"Processed {len(completed_task_ids)} completed tasks")

    async def _update_metrics(self, task_info: ScheduledTaskInfo) -> None:
        """Update scheduling metrics"""
        self._metrics.total_tasks_scheduled += 1

        if task_info.state == TaskState.COMPLETED:
            self._metrics.tasks_completed += 1

            # Update timing metrics
            if task_info.started_at and task_info.completed_at:
                execution_time = task_info.completed_at - task_info.started_at
                wait_time = task_info.started_at - task_info.queued_at

                # Update averages using exponential moving average
                alpha = 0.1
                self._metrics.average_execution_time = timedelta(
                    seconds=alpha * execution_time.total_seconds() +
                           (1 - alpha) * self._metrics.average_execution_time.total_seconds()
                )
                self._metrics.average_wait_time = timedelta(
                    seconds=alpha * wait_time.total_seconds() +
                           (1 - alpha) * self._metrics.average_wait_time.total_seconds()
                )

        elif task_info.state == TaskState.FAILED:
            self._metrics.tasks_failed += 1

        # Check deadline miss
        if (task_info.deadline and task_info.completed_at and
            task_info.completed_at > task_info.deadline):
            # Update deadline miss rate
            total_with_deadlines = len([t for t in self._completed_tasks.values() if t.deadline])
            if total_with_deadlines > 0:
                missed_deadlines = len([
                    t for t in self._completed_tasks.values()
                    if t.deadline and t.completed_at and t.completed_at > t.deadline
                ])
                self._metrics.deadline_miss_rate = missed_deadlines / total_with_deadlines

    async def _rebalancing_loop(self) -> None:
        """Background task for system rebalancing"""
        while not self._shutdown_event.is_set():
            try:
                await self._perform_rebalancing()
                await asyncio.sleep(self._rebalancing_interval)

            except Exception as e:
                logger.error(f"Error in rebalancing loop: {e}")
                await asyncio.sleep(self._rebalancing_interval)

    async def _perform_rebalancing(self) -> None:
        """Perform system rebalancing and optimization"""

        # Optimize resource allocations
        try:
            optimization_results = await self.resource_allocator.optimize_allocations()
            if optimization_results["reallocations_performed"] > 0:
                logger.info(f"Performed {optimization_results['reallocations_performed']} resource optimizations")

        except Exception as e:
            logger.error(f"Resource optimization failed: {e}")

        # Adjust scheduling parameters based on performance
        await self._adaptive_parameter_adjustment()

    async def _adaptive_parameter_adjustment(self) -> None:
        """Adjust scheduling parameters based on system performance"""

        if self._scheduling_mode != SchedulingMode.ADAPTIVE:
            return

        # Adjust concurrent task limit based on resource utilization
        resource_stats = self.resource_allocator.get_allocation_statistics()
        avg_utilization = sum(
            pool["utilization"] for pool in resource_stats["pool_utilization"].values()
        ) / len(resource_stats["pool_utilization"]) if resource_stats["pool_utilization"] else 0

        if avg_utilization > 0.9 and self._max_concurrent_tasks > 5:
            self._max_concurrent_tasks -= 1
            logger.info(f"Reduced max concurrent tasks to {self._max_concurrent_tasks} due to high utilization")
        elif avg_utilization < 0.5 and self._max_concurrent_tasks < 20:
            self._max_concurrent_tasks += 1
            logger.info(f"Increased max concurrent tasks to {self._max_concurrent_tasks} due to low utilization")

    async def _monitoring_loop(self) -> None:
        """Background monitoring and health checks"""
        while not self._shutdown_event.is_set():
            try:
                await self._collect_system_metrics()
                await asyncio.sleep(30)  # Collect metrics every 30 seconds

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(30)

    async def _collect_system_metrics(self) -> None:
        """Collect system-wide metrics"""

        # Update throughput
        completed_last_hour = len([
            t for t in self._completed_tasks.values()
            if t.completed_at and t.completed_at > datetime.now(datetime.timezone.utc) - timedelta(hours=1)
        ])
        self._metrics.throughput_per_hour = completed_last_hour

        # Update resource utilization
        resource_stats = self.resource_allocator.get_allocation_statistics()
        if resource_stats["pool_utilization"]:
            self._metrics.resource_utilization = sum(
                pool["utilization"] for pool in resource_stats["pool_utilization"].values()
            ) / len(resource_stats["pool_utilization"])

    # Public interface methods

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a scheduled or running task"""

        # Check scheduled tasks
        if task_id in self._scheduled_tasks:
            task_info = self._scheduled_tasks[task_id]
            task_info.state = TaskState.CANCELLED
            del self._scheduled_tasks[task_id]
            return True

        # Check running tasks
        if task_id in self._running_tasks:
            task_info = self._running_tasks[task_id]
            task_info.state = TaskState.CANCELLED

            # Release resources
            for allocation_id in task_info.resource_allocations.values():
                await self.resource_allocator.release_resources(allocation_id)

            del self._running_tasks[task_id]
            return True

        return False

    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific task"""

        # Check all task collections
        for task_dict in [self._scheduled_tasks, self._running_tasks, self._completed_tasks]:
            if task_id in task_dict:
                task_info = task_dict[task_id]
                return {
                    "task_id": task_id,
                    "state": task_info.state.value,
                    "priority": task_info.priority.value,
                    "queued_at": task_info.queued_at.isoformat(),
                    "scheduled_at": task_info.scheduled_at.isoformat() if task_info.scheduled_at else None,
                    "started_at": task_info.started_at.isoformat() if task_info.started_at else None,
                    "completed_at": task_info.completed_at.isoformat() if task_info.completed_at else None,
                    "deadline": task_info.deadline.isoformat() if task_info.deadline else None,
                    "resource_allocations": task_info.resource_allocations,
                    "retry_count": task_info.retry_count
                }

        return None

    def get_scheduling_statistics(self) -> Dict[str, Any]:
        """Get comprehensive scheduling statistics"""

        return {
            "metrics": {
                "total_tasks_scheduled": self._metrics.total_tasks_scheduled,
                "tasks_completed": self._metrics.tasks_completed,
                "tasks_failed": self._metrics.tasks_failed,
                "completion_rate": (self._metrics.tasks_completed / self._metrics.total_tasks_scheduled * 100) if self._metrics.total_tasks_scheduled > 0 else 0,
                "average_wait_time_seconds": self._metrics.average_wait_time.total_seconds(),
                "average_execution_time_seconds": self._metrics.average_execution_time.total_seconds(),
                "throughput_per_hour": self._metrics.throughput_per_hour,
                "resource_utilization": self._metrics.resource_utilization,
                "deadline_miss_rate": self._metrics.deadline_miss_rate
            },
            "current_state": {
                "queued_tasks": len(self._task_queue),
                "scheduled_tasks": len(self._scheduled_tasks),
                "running_tasks": len(self._running_tasks),
                "completed_tasks": len(self._completed_tasks),
                "max_concurrent_tasks": self._max_concurrent_tasks,
                "scheduling_mode": self._scheduling_mode.value
            },
            "system_components": {
                "dependency_resolver": self.dependency_resolver.get_dependency_statistics(),
                "resource_allocator": self.resource_allocator.get_allocation_statistics(),
                "deadlock_detector": self.deadlock_detector.get_deadlock_statistics()
            }
        }

    def register_task_callback(self, event_type: str, callback: Callable) -> None:
        """Register callback for task events"""
        self._task_callbacks[event_type].append(callback)

    async def set_scheduling_mode(self, mode: SchedulingMode) -> None:
        """Change scheduling mode"""
        self._scheduling_mode = mode
        logger.info(f"Changed scheduling mode to {mode.value}")

    def get_recent_events(self, event_type: Optional[str] = None, hours: int = 1) -> List[SchedulingEvent]:
        """Get recent scheduling events"""
        cutoff_time = datetime.now(datetime.timezone.utc) - timedelta(hours=hours)

        events = [
            event for event in self._scheduling_events
            if event.timestamp > cutoff_time and (event_type is None or event.event_type == event_type)
        ]

        return sorted(events, key=lambda e: e.timestamp, reverse=True)