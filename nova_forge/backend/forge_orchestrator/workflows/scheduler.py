"""
Nova Forge Workflow Scheduler

Advanced task scheduling system with resource-aware allocation, priority handling,
and intelligent timing optimization for multi-agent workflows.
"""

import asyncio
import heapq
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Tuple
from collections import defaultdict, deque

from ..db.connection_pool import DatabasePool
from ..telemetry.tracing import trace_scheduling_operation
from .workflow_models import AgentTask, ScheduledTask, SchedulingConstraint, ResourceRequirement


logger = logging.getLogger(__name__)


class SchedulingPolicy(Enum):
    """Task scheduling policies"""
    FIFO = "first_in_first_out"
    PRIORITY = "priority_based"
    SHORTEST_JOB = "shortest_job_first"
    DEADLINE = "earliest_deadline_first"
    RESOURCE_OPTIMAL = "resource_optimal"
    ADAPTIVE = "adaptive"


class TaskState(Enum):
    """Task scheduling states"""
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DEFERRED = "deferred"


@dataclass
class SchedulingMetrics:
    """Scheduling performance metrics"""
    total_tasks_scheduled: int = 0
    average_wait_time: float = 0.0
    average_execution_time: float = 0.0
    resource_utilization: float = 0.0
    deadline_miss_rate: float = 0.0
    throughput_per_hour: float = 0.0


@dataclass
class ResourcePool:
    """Resource pool for task execution"""
    name: str
    capacity: int
    available: int
    reserved: int = 0
    resource_type: str = "compute"
    attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchedulingContext:
    """Context for scheduling decisions"""
    current_time: datetime
    available_resources: Dict[str, ResourcePool]
    active_tasks: List[ScheduledTask]
    queue_length: int
    system_load: float
    policy_config: Dict[str, Any] = field(default_factory=dict)


class TaskScheduler:
    """
    Advanced task scheduler for Nova Forge workflows.

    Features:
    - Multiple scheduling algorithms
    - Resource-aware scheduling
    - Priority and deadline management
    - Adaptive scheduling based on system performance
    - Real-time scheduling metrics
    """

    def __init__(
        self,
        db_pool: DatabasePool,
        default_policy: SchedulingPolicy = SchedulingPolicy.ADAPTIVE
    ):
        self.db_pool = db_pool
        self.default_policy = default_policy

        # Task queues and scheduling state
        self._task_queue: List[Tuple[float, int, ScheduledTask]] = []  # Priority queue
        self._scheduled_tasks: Dict[str, ScheduledTask] = {}
        self._running_tasks: Dict[str, ScheduledTask] = {}
        self._completed_tasks: deque = deque(maxlen=1000)

        # Resource management
        self._resource_pools: Dict[str, ResourcePool] = {}
        self._resource_reservations: Dict[str, Set[str]] = defaultdict(set)

        # Scheduling optimization
        self._task_counter = 0
        self._scheduling_history: List[Dict[str, Any]] = []
        self._metrics = SchedulingMetrics()

        # Configuration
        self._max_concurrent_tasks = 10
        self._scheduling_interval = 1.0  # seconds
        self._adaptive_threshold = 0.8

        # Background tasks
        self._scheduler_task: Optional[asyncio.Task] = None
        self._metrics_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()

        logger.info(f"TaskScheduler initialized with policy: {default_policy}")

    async def initialize(self) -> None:
        """Initialize scheduler components"""
        try:
            # Initialize resource pools
            await self._initialize_resource_pools()

            # Load scheduled tasks from persistence
            await self._load_scheduled_tasks()

            # Start background scheduling loop
            self._scheduler_task = asyncio.create_task(self._scheduling_loop())
            self._metrics_task = asyncio.create_task(self._metrics_collection_loop())

            logger.info("TaskScheduler initialization complete")

        except Exception as e:
            logger.error(f"Failed to initialize TaskScheduler: {e}")
            raise

    @trace_scheduling_operation
    async def schedule_task(
        self,
        task: AgentTask,
        priority: float = 1.0,
        deadline: Optional[datetime] = None,
        constraints: Optional[List[SchedulingConstraint]] = None
    ) -> str:
        """Schedule a task for execution"""
        try:
            # Create scheduled task
            scheduled_task = ScheduledTask(
                id=str(self._task_counter),
                task=task,
                priority=priority,
                deadline=deadline,
                constraints=constraints or [],
                created_at=datetime.now(datetime.timezone.utc),
                state=TaskState.PENDING
            )

            self._task_counter += 1

            # Validate task requirements
            if not await self._validate_task_requirements(scheduled_task):
                raise ValueError(f"Task {task.id} requirements cannot be satisfied")

            # Add to scheduling queue
            queue_priority = self._calculate_queue_priority(scheduled_task)
            heapq.heappush(self._task_queue, (queue_priority, self._task_counter, scheduled_task))

            self._scheduled_tasks[scheduled_task.id] = scheduled_task

            # Persist task
            await self._save_scheduled_task(scheduled_task)

            logger.info(f"Scheduled task {task.id} with priority {priority}")
            return scheduled_task.id

        except Exception as e:
            logger.error(f"Failed to schedule task {task.id}: {e}")
            raise

    async def cancel_task(self, scheduled_task_id: str) -> bool:
        """Cancel a scheduled task"""
        try:
            scheduled_task = self._scheduled_tasks.get(scheduled_task_id)
            if not scheduled_task:
                return False

            if scheduled_task.state in [TaskState.RUNNING, TaskState.COMPLETED]:
                logger.warning(f"Cannot cancel task {scheduled_task_id} in state {scheduled_task.state}")
                return False

            # Update state
            scheduled_task.state = TaskState.CANCELLED
            scheduled_task.completed_at = datetime.now(datetime.timezone.utc)

            # Release resources
            await self._release_task_resources(scheduled_task)

            # Remove from active tracking
            if scheduled_task_id in self._scheduled_tasks:
                del self._scheduled_tasks[scheduled_task_id]

            logger.info(f"Cancelled scheduled task {scheduled_task_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to cancel task {scheduled_task_id}: {e}")
            return False

    async def reschedule_task(
        self,
        scheduled_task_id: str,
        new_priority: Optional[float] = None,
        new_deadline: Optional[datetime] = None
    ) -> bool:
        """Reschedule a task with new parameters"""
        try:
            scheduled_task = self._scheduled_tasks.get(scheduled_task_id)
            if not scheduled_task or scheduled_task.state != TaskState.PENDING:
                return False

            # Update parameters
            if new_priority is not None:
                scheduled_task.priority = new_priority
            if new_deadline is not None:
                scheduled_task.deadline = new_deadline

            # Rebuild queue priority
            new_queue_priority = self._calculate_queue_priority(scheduled_task)

            # Re-add to queue (remove old entry will be handled in scheduling loop)
            heapq.heappush(self._task_queue, (new_queue_priority, self._task_counter, scheduled_task))
            self._task_counter += 1

            logger.info(f"Rescheduled task {scheduled_task_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to reschedule task {scheduled_task_id}: {e}")
            return False

    async def get_task_status(self, scheduled_task_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a scheduled task"""
        scheduled_task = self._scheduled_tasks.get(scheduled_task_id)
        if not scheduled_task:
            return None

        return {
            "id": scheduled_task.id,
            "task_id": scheduled_task.task.id,
            "state": scheduled_task.state.value,
            "priority": scheduled_task.priority,
            "created_at": scheduled_task.created_at.isoformat(),
            "scheduled_at": scheduled_task.scheduled_at.isoformat() if scheduled_task.scheduled_at else None,
            "started_at": scheduled_task.started_at.isoformat() if scheduled_task.started_at else None,
            "completed_at": scheduled_task.completed_at.isoformat() if scheduled_task.completed_at else None,
            "deadline": scheduled_task.deadline.isoformat() if scheduled_task.deadline else None,
            "estimated_duration": scheduled_task.task.estimated_duration_minutes,
            "resources_allocated": scheduled_task.allocated_resources
        }

    async def get_queue_status(self) -> Dict[str, Any]:
        """Get current scheduling queue status"""
        pending_count = len([t for t in self._scheduled_tasks.values() if t.state == TaskState.PENDING])
        running_count = len(self._running_tasks)

        return {
            "pending_tasks": pending_count,
            "running_tasks": running_count,
            "queue_length": len(self._task_queue),
            "total_scheduled": len(self._scheduled_tasks),
            "resource_pools": {
                name: {
                    "capacity": pool.capacity,
                    "available": pool.available,
                    "utilization": (pool.capacity - pool.available) / pool.capacity
                }
                for name, pool in self._resource_pools.items()
            },
            "metrics": {
                "average_wait_time": self._metrics.average_wait_time,
                "throughput_per_hour": self._metrics.throughput_per_hour,
                "resource_utilization": self._metrics.resource_utilization
            }
        }

    async def set_scheduling_policy(self, policy: SchedulingPolicy, config: Optional[Dict[str, Any]] = None) -> None:
        """Change the scheduling policy"""
        self.default_policy = policy
        if config:
            # Update policy-specific configuration
            pass

        logger.info(f"Changed scheduling policy to {policy}")

    async def _scheduling_loop(self) -> None:
        """Main scheduling loop"""
        while not self._shutdown_event.is_set():
            try:
                await self._schedule_next_tasks()
                await asyncio.sleep(self._scheduling_interval)

            except Exception as e:
                logger.error(f"Error in scheduling loop: {e}")
                await asyncio.sleep(self._scheduling_interval)

    async def _schedule_next_tasks(self) -> None:
        """Schedule next available tasks"""
        current_time = datetime.now(datetime.timezone.utc)
        scheduled_count = 0

        # Process queue until no more tasks can be scheduled
        while (self._task_queue and
               len(self._running_tasks) < self._max_concurrent_tasks and
               scheduled_count < 5):  # Limit per cycle

            # Get highest priority task
            try:
                queue_priority, counter, scheduled_task = heapq.heappop(self._task_queue)
            except IndexError:
                break

            # Skip if task no longer valid
            if (scheduled_task.id not in self._scheduled_tasks or
                scheduled_task.state != TaskState.PENDING):
                continue

            # Check if task can be scheduled now
            if await self._can_schedule_task(scheduled_task, current_time):
                await self._execute_scheduled_task(scheduled_task)
                scheduled_count += 1
            else:
                # Put back in queue if not ready
                heapq.heappush(self._task_queue, (queue_priority, counter, scheduled_task))
                break

    async def _can_schedule_task(self, scheduled_task: ScheduledTask, current_time: datetime) -> bool:
        """Check if task can be scheduled now"""
        # Check resource availability
        if not await self._check_resource_availability(scheduled_task):
            return False

        # Check constraints
        for constraint in scheduled_task.constraints:
            if not await self._check_constraint(constraint, current_time):
                return False

        # Check deadline feasibility
        if scheduled_task.deadline:
            estimated_completion = current_time + timedelta(
                minutes=scheduled_task.task.estimated_duration_minutes or 30
            )
            if estimated_completion > scheduled_task.deadline:
                logger.warning(f"Task {scheduled_task.id} may miss deadline")

        return True

    async def _execute_scheduled_task(self, scheduled_task: ScheduledTask) -> None:
        """Execute a scheduled task"""
        try:
            # Reserve resources
            await self._reserve_task_resources(scheduled_task)

            # Update state
            scheduled_task.state = TaskState.SCHEDULED
            scheduled_task.scheduled_at = datetime.now(datetime.timezone.utc)

            # Move to running tasks
            self._running_tasks[scheduled_task.id] = scheduled_task

            logger.info(f"Executing scheduled task {scheduled_task.id}")

            # This would integrate with the workflow engine to actually execute
            # For now, simulate execution
            asyncio.create_task(self._simulate_task_execution(scheduled_task))

        except Exception as e:
            logger.error(f"Failed to execute scheduled task {scheduled_task.id}: {e}")
            scheduled_task.state = TaskState.FAILED
            await self._release_task_resources(scheduled_task)

    async def _simulate_task_execution(self, scheduled_task: ScheduledTask) -> None:
        """Simulate task execution (placeholder)"""
        try:
            # Update to running
            scheduled_task.state = TaskState.RUNNING
            scheduled_task.started_at = datetime.now(datetime.timezone.utc)

            # Simulate execution time
            duration = scheduled_task.task.estimated_duration_minutes or 5
            await asyncio.sleep(min(duration * 0.1, 30))  # Scale down for testing

            # Complete task
            scheduled_task.state = TaskState.COMPLETED
            scheduled_task.completed_at = datetime.now(datetime.timezone.utc)

            # Update metrics
            await self._update_completion_metrics(scheduled_task)

            logger.info(f"Completed scheduled task {scheduled_task.id}")

        except Exception as e:
            logger.error(f"Task execution failed for {scheduled_task.id}: {e}")
            scheduled_task.state = TaskState.FAILED
            scheduled_task.completed_at = datetime.now(datetime.timezone.utc)

        finally:
            # Release resources and cleanup
            await self._release_task_resources(scheduled_task)
            if scheduled_task.id in self._running_tasks:
                del self._running_tasks[scheduled_task.id]

            # Archive completed task
            self._completed_tasks.append(scheduled_task)

    def _calculate_queue_priority(self, scheduled_task: ScheduledTask) -> float:
        """Calculate priority for queue ordering (lower value = higher priority)"""
        current_time = datetime.now(datetime.timezone.utc)

        if self.default_policy == SchedulingPolicy.PRIORITY:
            return -scheduled_task.priority  # Higher priority = lower queue value

        elif self.default_policy == SchedulingPolicy.DEADLINE:
            if scheduled_task.deadline:
                time_to_deadline = (scheduled_task.deadline - current_time).total_seconds()
                return time_to_deadline
            return float('inf')

        elif self.default_policy == SchedulingPolicy.SHORTEST_JOB:
            return scheduled_task.task.estimated_duration_minutes or 30

        elif self.default_policy == SchedulingPolicy.FIFO:
            return scheduled_task.created_at.timestamp()

        elif self.default_policy == SchedulingPolicy.ADAPTIVE:
            # Adaptive algorithm considering multiple factors
            priority_score = -scheduled_task.priority * 0.4

            if scheduled_task.deadline:
                time_to_deadline = (scheduled_task.deadline - current_time).total_seconds()
                deadline_score = time_to_deadline / 3600.0 * 0.3  # Normalize to hours
            else:
                deadline_score = 0

            duration_score = (scheduled_task.task.estimated_duration_minutes or 30) / 60.0 * 0.2

            wait_time = (current_time - scheduled_task.created_at).total_seconds()
            aging_score = -(wait_time / 3600.0) * 0.1  # Prevent starvation

            return priority_score + deadline_score + duration_score + aging_score

        else:
            return float('inf')

    async def _validate_task_requirements(self, scheduled_task: ScheduledTask) -> bool:
        """Validate that task requirements can be satisfied"""
        # Check if required capabilities exist in the system
        # This would integrate with the coordinator
        return True

    async def _check_resource_availability(self, scheduled_task: ScheduledTask) -> bool:
        """Check if required resources are available"""
        for requirement in scheduled_task.task.resource_requirements:
            pool = self._resource_pools.get(requirement.resource_type)
            if not pool or pool.available < requirement.amount:
                return False
        return True

    async def _check_constraint(self, constraint: SchedulingConstraint, current_time: datetime) -> bool:
        """Check if scheduling constraint is satisfied"""
        # Implement constraint checking logic
        return True

    async def _reserve_task_resources(self, scheduled_task: ScheduledTask) -> None:
        """Reserve resources for task execution"""
        allocated_resources = {}

        for requirement in scheduled_task.task.resource_requirements:
            pool = self._resource_pools.get(requirement.resource_type)
            if pool and pool.available >= requirement.amount:
                pool.available -= requirement.amount
                pool.reserved += requirement.amount
                allocated_resources[requirement.resource_type] = requirement.amount

        scheduled_task.allocated_resources = allocated_resources

    async def _release_task_resources(self, scheduled_task: ScheduledTask) -> None:
        """Release resources allocated to task"""
        for resource_type, amount in scheduled_task.allocated_resources.items():
            pool = self._resource_pools.get(resource_type)
            if pool:
                pool.available += amount
                pool.reserved -= amount

        scheduled_task.allocated_resources = {}

    async def _update_completion_metrics(self, scheduled_task: ScheduledTask) -> None:
        """Update scheduling metrics based on task completion"""
        if not scheduled_task.started_at or not scheduled_task.completed_at:
            return

        # Calculate wait time
        wait_time = (scheduled_task.started_at - scheduled_task.created_at).total_seconds()

        # Calculate execution time
        execution_time = (scheduled_task.completed_at - scheduled_task.started_at).total_seconds()

        # Update metrics with exponential moving average
        alpha = 0.1
        self._metrics.average_wait_time = (
            alpha * wait_time + (1 - alpha) * self._metrics.average_wait_time
        )
        self._metrics.average_execution_time = (
            alpha * execution_time + (1 - alpha) * self._metrics.average_execution_time
        )

        self._metrics.total_tasks_scheduled += 1

        # Check deadline compliance
        if scheduled_task.deadline and scheduled_task.completed_at > scheduled_task.deadline:
            # Update deadline miss rate
            pass

    async def _metrics_collection_loop(self) -> None:
        """Background metrics collection"""
        while not self._shutdown_event.is_set():
            try:
                await self._collect_system_metrics()
                await asyncio.sleep(60)  # Collect every minute

            except Exception as e:
                logger.error(f"Error in metrics collection: {e}")
                await asyncio.sleep(60)

    async def _collect_system_metrics(self) -> None:
        """Collect system-wide scheduling metrics"""
        # Calculate resource utilization
        total_capacity = sum(pool.capacity for pool in self._resource_pools.values())
        total_used = sum(pool.capacity - pool.available for pool in self._resource_pools.values())

        if total_capacity > 0:
            self._metrics.resource_utilization = total_used / total_capacity

        # Calculate throughput
        completed_last_hour = len([
            task for task in self._completed_tasks
            if task.completed_at and task.completed_at > datetime.now(datetime.timezone.utc) - timedelta(hours=1)
        ])
        self._metrics.throughput_per_hour = completed_last_hour

    async def _initialize_resource_pools(self) -> None:
        """Initialize resource pools"""
        # Default resource pools
        self._resource_pools = {
            "cpu": ResourcePool("cpu", capacity=100, available=100, resource_type="compute"),
            "memory": ResourcePool("memory", capacity=1000, available=1000, resource_type="memory"),
            "network": ResourcePool("network", capacity=50, available=50, resource_type="network"),
            "storage": ResourcePool("storage", capacity=500, available=500, resource_type="storage")
        }

    async def _load_scheduled_tasks(self) -> None:
        """Load scheduled tasks from persistence"""
        # This would load from database
        pass

    async def _save_scheduled_task(self, scheduled_task: ScheduledTask) -> None:
        """Save scheduled task to persistence"""
        # This would save to database
        pass

    async def shutdown(self) -> None:
        """Gracefully shutdown the scheduler"""
        logger.info("Shutting down TaskScheduler...")

        self._shutdown_event.set()

        # Cancel background tasks
        if self._scheduler_task:
            self._scheduler_task.cancel()
        if self._metrics_task:
            self._metrics_task.cancel()

        # Wait for running tasks to complete (with timeout)
        if self._running_tasks:
            logger.info(f"Waiting for {len(self._running_tasks)} running tasks...")
            await asyncio.sleep(5)

        # Cancel remaining tasks
        for task_id in list(self._running_tasks.keys()):
            await self.cancel_task(task_id)

        logger.info("TaskScheduler shutdown complete")