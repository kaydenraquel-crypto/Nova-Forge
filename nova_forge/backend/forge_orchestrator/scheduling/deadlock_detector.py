"""
Nova Forge Deadlock Detection and Prevention System

Advanced deadlock detection with prevention strategies, recovery mechanisms,
and real-time monitoring for distributed task execution environments.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Callable
from collections import defaultdict, deque
import threading
import time

from ..workflows.workflow_models import AgentTask


logger = logging.getLogger(__name__)


class DeadlockType(Enum):
    """Types of deadlocks that can occur"""
    CIRCULAR_DEPENDENCY = "circular_dependency"
    RESOURCE_DEADLOCK = "resource_deadlock"
    AGENT_DEADLOCK = "agent_deadlock"
    TEMPORAL_DEADLOCK = "temporal_deadlock"
    NESTED_DEADLOCK = "nested_deadlock"


class DeadlockSeverity(Enum):
    """Severity levels for deadlock incidents"""
    LOW = "low"           # Minor impact, can wait
    MEDIUM = "medium"     # Moderate impact, should resolve soon
    HIGH = "high"         # Significant impact, needs attention
    CRITICAL = "critical" # System-threatening, immediate action required


class RecoveryStrategy(Enum):
    """Deadlock recovery strategies"""
    ABORT_YOUNGEST = "abort_youngest"         # Abort newest transaction
    ABORT_OLDEST = "abort_oldest"             # Abort oldest transaction
    ABORT_LEAST_COST = "abort_least_cost"     # Abort least expensive transaction
    RESOURCE_PREEMPTION = "resource_preemption" # Preempt resources
    PRIORITY_OVERRIDE = "priority_override"   # Override priority assignments
    TIMEOUT_RESOLUTION = "timeout_resolution" # Let timeout resolve
    MANUAL_INTERVENTION = "manual_intervention" # Require human intervention


@dataclass
class DeadlockIncident:
    """Record of a deadlock incident"""
    id: str
    deadlock_type: DeadlockType
    severity: DeadlockSeverity
    detected_at: datetime
    involved_tasks: List[str]
    involved_resources: List[str]
    cycle_path: List[str]
    recovery_strategy: Optional[RecoveryStrategy] = None
    resolved_at: Optional[datetime] = None
    recovery_actions: List[str] = field(default_factory=list)
    cost_estimate: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ResourceLock:
    """Represents a resource lock held by a task"""
    resource_id: str
    holder_task_id: str
    acquired_at: datetime
    lock_type: str = "exclusive"
    timeout: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WaitingRequest:
    """Represents a task waiting for a resource"""
    task_id: str
    resource_id: str
    requested_at: datetime
    timeout: Optional[datetime] = None
    priority: float = 1.0


class DeadlockDetector:
    """
    Advanced deadlock detection and prevention system.

    Features:
    - Multiple deadlock detection algorithms
    - Real-time monitoring and prevention
    - Intelligent recovery strategies
    - Cost-based resolution decisions
    - Comprehensive incident tracking
    """

    def __init__(self):
        # Deadlock tracking
        self._resource_locks: Dict[str, ResourceLock] = {}
        self._waiting_requests: Dict[str, List[WaitingRequest]] = defaultdict(list)
        self._task_dependencies: Dict[str, Set[str]] = defaultdict(set)

        # Detection state
        self._deadlock_incidents: List[DeadlockIncident] = []
        self._detection_running = False
        self._last_detection_time: Optional[datetime] = None

        # Configuration
        self._detection_interval = 5.0  # seconds
        self._timeout_threshold = 300.0  # 5 minutes
        self._max_incident_history = 1000

        # Callbacks
        self._deadlock_callbacks: List[Callable] = []
        self._recovery_callbacks: List[Callable] = []

        # Background detection task
        self._detection_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()

    async def start_detection(self) -> None:
        """Start background deadlock detection"""
        if not self._detection_running:
            self._detection_running = True
            self._detection_task = asyncio.create_task(self._detection_loop())
            logger.info("Deadlock detection started")

    async def stop_detection(self) -> None:
        """Stop background deadlock detection"""
        self._detection_running = False
        self._shutdown_event.set()

        if self._detection_task:
            await self._detection_task

        logger.info("Deadlock detection stopped")

    async def _detection_loop(self) -> None:
        """Main deadlock detection loop"""
        while self._detection_running and not self._shutdown_event.is_set():
            try:
                await self._perform_detection_cycle()
                await asyncio.sleep(self._detection_interval)

            except Exception as e:
                logger.error(f"Error in deadlock detection loop: {e}")
                await asyncio.sleep(self._detection_interval)

    async def _perform_detection_cycle(self) -> None:
        """Perform one cycle of deadlock detection"""
        self._last_detection_time = datetime.now(datetime.timezone.utc)

        # Detect different types of deadlocks
        circular_deadlocks = await self._detect_circular_dependencies()
        resource_deadlocks = await self._detect_resource_deadlocks()
        timeout_deadlocks = await self._detect_timeout_deadlocks()

        # Process detected deadlocks
        all_deadlocks = circular_deadlocks + resource_deadlocks + timeout_deadlocks

        for deadlock in all_deadlocks:
            await self._handle_deadlock_incident(deadlock)

    async def _detect_circular_dependencies(self) -> List[DeadlockIncident]:
        """Detect circular dependency deadlocks"""
        deadlocks = []

        # Build wait-for graph
        wait_for_graph = defaultdict(set)

        for resource_id, waiting_list in self._waiting_requests.items():
            lock = self._resource_locks.get(resource_id)
            if lock:
                holder_task = lock.holder_task_id
                for waiting_request in waiting_list:
                    wait_for_graph[waiting_request.task_id].add(holder_task)

        # Detect cycles using DFS
        visited = set()
        rec_stack = set()

        def dfs(task_id: str, path: List[str]) -> Optional[List[str]]:
            if task_id in rec_stack:
                # Found cycle
                cycle_start = path.index(task_id)
                return path[cycle_start:] + [task_id]

            if task_id in visited:
                return None

            visited.add(task_id)
            rec_stack.add(task_id)

            for dependent_task in wait_for_graph[task_id]:
                cycle = dfs(dependent_task, path + [task_id])
                if cycle:
                    return cycle

            rec_stack.remove(task_id)
            return None

        # Check all tasks for cycles
        for task_id in wait_for_graph:
            if task_id not in visited:
                cycle = dfs(task_id, [])
                if cycle:
                    deadlock = DeadlockIncident(
                        id=f"circular_{int(time.time())}_{len(deadlocks)}",
                        deadlock_type=DeadlockType.CIRCULAR_DEPENDENCY,
                        severity=self._assess_deadlock_severity(cycle),
                        detected_at=datetime.now(datetime.timezone.utc),
                        involved_tasks=cycle[:-1],  # Remove duplicate last element
                        involved_resources=self._get_resources_for_tasks(cycle),
                        cycle_path=cycle
                    )
                    deadlocks.append(deadlock)

        return deadlocks

    async def _detect_resource_deadlocks(self) -> List[DeadlockIncident]:
        """Detect resource-based deadlocks"""
        deadlocks = []

        # Look for mutual waiting on resources
        resource_groups = defaultdict(list)

        # Group waiting requests by resource
        for resource_id, waiting_list in self._waiting_requests.items():
            if len(waiting_list) > 1:
                resource_groups[resource_id] = waiting_list

        # Check for cross-dependencies
        for resource_id, waiting_list in resource_groups.items():
            if len(waiting_list) >= 2:
                # Check if any waiting tasks hold resources that others need
                for i, request1 in enumerate(waiting_list):
                    for j, request2 in enumerate(waiting_list[i+1:], i+1):
                        # Check if these tasks are mutually blocking
                        if self._are_tasks_mutually_blocking(request1.task_id, request2.task_id):
                            deadlock = DeadlockIncident(
                                id=f"resource_{int(time.time())}_{len(deadlocks)}",
                                deadlock_type=DeadlockType.RESOURCE_DEADLOCK,
                                severity=DeadlockSeverity.MEDIUM,
                                detected_at=datetime.now(datetime.timezone.utc),
                                involved_tasks=[request1.task_id, request2.task_id],
                                involved_resources=[resource_id],
                                cycle_path=[request1.task_id, request2.task_id, request1.task_id]
                            )
                            deadlocks.append(deadlock)

        return deadlocks

    async def _detect_timeout_deadlocks(self) -> List[DeadlockIncident]:
        """Detect deadlocks caused by timeouts"""
        deadlocks = []
        current_time = datetime.now(datetime.timezone.utc)

        # Check for long-waiting requests
        for resource_id, waiting_list in self._waiting_requests.items():
            for request in waiting_list:
                wait_time = (current_time - request.requested_at).total_seconds()

                if wait_time > self._timeout_threshold:
                    # Check if this is part of a larger deadlock
                    if self._is_timeout_deadlock(request):
                        deadlock = DeadlockIncident(
                            id=f"timeout_{int(time.time())}_{request.task_id}",
                            deadlock_type=DeadlockType.TEMPORAL_DEADLOCK,
                            severity=DeadlockSeverity.HIGH,
                            detected_at=current_time,
                            involved_tasks=[request.task_id],
                            involved_resources=[resource_id],
                            cycle_path=[request.task_id],
                            metadata={"wait_time_seconds": wait_time}
                        )
                        deadlocks.append(deadlock)

        return deadlocks

    def _are_tasks_mutually_blocking(self, task1_id: str, task2_id: str) -> bool:
        """Check if two tasks are mutually blocking each other"""
        # Task1 holds resources that Task2 needs
        task1_resources = {lock.resource_id for lock in self._resource_locks.values()
                          if lock.holder_task_id == task1_id}

        task2_waiting = {req.resource_id for req in
                        [req for reqs in self._waiting_requests.values() for req in reqs]
                        if req.task_id == task2_id}

        # Task2 holds resources that Task1 needs
        task2_resources = {lock.resource_id for lock in self._resource_locks.values()
                          if lock.holder_task_id == task2_id}

        task1_waiting = {req.resource_id for req in
                        [req for reqs in self._waiting_requests.values() for req in reqs]
                        if req.task_id == task1_id}

        # Check for mutual blocking
        return (bool(task1_resources & task2_waiting) and
                bool(task2_resources & task1_waiting))

    def _is_timeout_deadlock(self, request: WaitingRequest) -> bool:
        """Determine if a timeout is part of a deadlock"""
        # Simple heuristic: if the task has been waiting long and the holder
        # is also waiting for something, it might be a deadlock
        resource_lock = self._resource_locks.get(request.resource_id)
        if not resource_lock:
            return False

        holder_task = resource_lock.holder_task_id

        # Check if holder is waiting for resources
        holder_waiting = any(
            any(req.task_id == holder_task for req in waiting_list)
            for waiting_list in self._waiting_requests.values()
        )

        return holder_waiting

    def _assess_deadlock_severity(self, cycle: List[str]) -> DeadlockSeverity:
        """Assess the severity of a deadlock"""
        cycle_length = len(set(cycle[:-1]))  # Remove duplicate last element

        if cycle_length <= 2:
            return DeadlockSeverity.LOW
        elif cycle_length <= 4:
            return DeadlockSeverity.MEDIUM
        elif cycle_length <= 8:
            return DeadlockSeverity.HIGH
        else:
            return DeadlockSeverity.CRITICAL

    def _get_resources_for_tasks(self, task_ids: List[str]) -> List[str]:
        """Get resources involved with the given tasks"""
        resources = set()

        for task_id in task_ids:
            # Resources held by task
            for lock in self._resource_locks.values():
                if lock.holder_task_id == task_id:
                    resources.add(lock.resource_id)

            # Resources requested by task
            for resource_id, waiting_list in self._waiting_requests.items():
                if any(req.task_id == task_id for req in waiting_list):
                    resources.add(resource_id)

        return list(resources)

    async def _handle_deadlock_incident(self, incident: DeadlockIncident) -> None:
        """Handle a detected deadlock incident"""
        # Add to incident history
        self._deadlock_incidents.append(incident)

        # Trim history if needed
        if len(self._deadlock_incidents) > self._max_incident_history:
            self._deadlock_incidents = self._deadlock_incidents[-self._max_incident_history:]

        logger.warning(f"Deadlock detected: {incident.deadlock_type.value} involving tasks {incident.involved_tasks}")

        # Notify callbacks
        for callback in self._deadlock_callbacks:
            try:
                await callback(incident)
            except Exception as e:
                logger.error(f"Error in deadlock callback: {e}")

        # Attempt automatic recovery
        if incident.severity in [DeadlockSeverity.HIGH, DeadlockSeverity.CRITICAL]:
            await self._attempt_automatic_recovery(incident)

    async def _attempt_automatic_recovery(self, incident: DeadlockIncident) -> None:
        """Attempt automatic recovery from deadlock"""
        strategy = self._select_recovery_strategy(incident)
        incident.recovery_strategy = strategy

        logger.info(f"Attempting recovery for deadlock {incident.id} using strategy: {strategy.value}")

        try:
            if strategy == RecoveryStrategy.ABORT_YOUNGEST:
                await self._abort_youngest_task(incident)
            elif strategy == RecoveryStrategy.ABORT_LEAST_COST:
                await self._abort_least_cost_task(incident)
            elif strategy == RecoveryStrategy.RESOURCE_PREEMPTION:
                await self._preempt_resources(incident)
            elif strategy == RecoveryStrategy.TIMEOUT_RESOLUTION:
                await self._apply_timeout_resolution(incident)
            else:
                logger.warning(f"Recovery strategy {strategy.value} not implemented for automatic recovery")

            incident.resolved_at = datetime.now(datetime.timezone.utc)

            # Notify recovery callbacks
            for callback in self._recovery_callbacks:
                try:
                    await callback(incident)
                except Exception as e:
                    logger.error(f"Error in recovery callback: {e}")

        except Exception as e:
            logger.error(f"Failed to recover from deadlock {incident.id}: {e}")

    def _select_recovery_strategy(self, incident: DeadlockIncident) -> RecoveryStrategy:
        """Select the best recovery strategy for a deadlock"""
        if incident.deadlock_type == DeadlockType.CIRCULAR_DEPENDENCY:
            if len(incident.involved_tasks) == 2:
                return RecoveryStrategy.ABORT_LEAST_COST
            else:
                return RecoveryStrategy.ABORT_YOUNGEST

        elif incident.deadlock_type == DeadlockType.RESOURCE_DEADLOCK:
            return RecoveryStrategy.RESOURCE_PREEMPTION

        elif incident.deadlock_type == DeadlockType.TEMPORAL_DEADLOCK:
            return RecoveryStrategy.TIMEOUT_RESOLUTION

        else:
            return RecoveryStrategy.ABORT_YOUNGEST

    async def _abort_youngest_task(self, incident: DeadlockIncident) -> None:
        """Abort the youngest task involved in the deadlock"""
        if not incident.involved_tasks:
            return

        # Find youngest task (most recently started)
        youngest_task = None
        youngest_time = None

        for task_id in incident.involved_tasks:
            # Find when this task acquired its first resource
            task_locks = [lock for lock in self._resource_locks.values()
                         if lock.holder_task_id == task_id]

            if task_locks:
                earliest_lock = min(task_locks, key=lambda l: l.acquired_at)
                if youngest_time is None or earliest_lock.acquired_at > youngest_time:
                    youngest_time = earliest_lock.acquired_at
                    youngest_task = task_id

        if youngest_task:
            await self._abort_task(youngest_task, incident)
            incident.recovery_actions.append(f"Aborted youngest task: {youngest_task}")

    async def _abort_least_cost_task(self, incident: DeadlockIncident) -> None:
        """Abort the task with the least estimated cost"""
        if not incident.involved_tasks:
            return

        # Calculate cost for each task (simplified heuristic)
        task_costs = {}
        for task_id in incident.involved_tasks:
            # Cost = number of resources held + time since first acquisition
            num_resources = len([lock for lock in self._resource_locks.values()
                               if lock.holder_task_id == task_id])

            time_cost = 0
            task_locks = [lock for lock in self._resource_locks.values()
                         if lock.holder_task_id == task_id]
            if task_locks:
                earliest_lock = min(task_locks, key=lambda l: l.acquired_at)
                time_cost = (datetime.now(datetime.timezone.utc) - earliest_lock.acquired_at).total_seconds()

            task_costs[task_id] = num_resources + (time_cost / 60.0)  # Normalize time to minutes

        # Select task with minimum cost
        if task_costs:
            least_cost_task = min(task_costs, key=task_costs.get)
            await self._abort_task(least_cost_task, incident)
            incident.recovery_actions.append(f"Aborted least cost task: {least_cost_task} (cost: {task_costs[least_cost_task]:.2f})")

    async def _preempt_resources(self, incident: DeadlockIncident) -> None:
        """Preempt resources to break deadlock"""
        # Find a resource that can be safely preempted
        for resource_id in incident.involved_resources:
            lock = self._resource_locks.get(resource_id)
            if lock and self._can_preempt_resource(resource_id):
                await self._release_resource(resource_id)
                incident.recovery_actions.append(f"Preempted resource: {resource_id}")
                break

    def _can_preempt_resource(self, resource_id: str) -> bool:
        """Check if a resource can be safely preempted"""
        # Simple heuristic: allow preemption if resource type supports it
        # In a real implementation, this would check resource properties
        return resource_id.startswith("preemptable_")

    async def _apply_timeout_resolution(self, incident: DeadlockIncident) -> None:
        """Apply timeout-based resolution"""
        # Force timeout on the longest waiting request
        longest_wait = None
        longest_request = None

        for resource_id in incident.involved_resources:
            waiting_list = self._waiting_requests.get(resource_id, [])
            for request in waiting_list:
                wait_time = (datetime.now(datetime.timezone.utc) - request.requested_at).total_seconds()
                if longest_wait is None or wait_time > longest_wait:
                    longest_wait = wait_time
                    longest_request = request

        if longest_request:
            await self._timeout_request(longest_request)
            incident.recovery_actions.append(f"Timed out request: {longest_request.task_id} for {longest_request.resource_id}")

    async def _abort_task(self, task_id: str, incident: DeadlockIncident) -> None:
        """Abort a task and release its resources"""
        # Release all resources held by the task
        resources_to_release = []
        for resource_id, lock in list(self._resource_locks.items()):
            if lock.holder_task_id == task_id:
                resources_to_release.append(resource_id)

        for resource_id in resources_to_release:
            await self._release_resource(resource_id)

        # Remove waiting requests from the task
        for resource_id in list(self._waiting_requests.keys()):
            self._waiting_requests[resource_id] = [
                req for req in self._waiting_requests[resource_id]
                if req.task_id != task_id
            ]
            if not self._waiting_requests[resource_id]:
                del self._waiting_requests[resource_id]

        logger.info(f"Aborted task {task_id} for deadlock recovery")

    async def _release_resource(self, resource_id: str) -> None:
        """Release a resource lock"""
        if resource_id in self._resource_locks:
            del self._resource_locks[resource_id]
            logger.debug(f"Released resource {resource_id}")

    async def _timeout_request(self, request: WaitingRequest) -> None:
        """Timeout a waiting request"""
        resource_id = request.resource_id
        if resource_id in self._waiting_requests:
            self._waiting_requests[resource_id] = [
                req for req in self._waiting_requests[resource_id]
                if req.task_id != request.task_id
            ]
            if not self._waiting_requests[resource_id]:
                del self._waiting_requests[resource_id]

        logger.debug(f"Timed out request from {request.task_id} for {resource_id}")

    # Public interface methods

    async def acquire_resource(
        self,
        task_id: str,
        resource_id: str,
        timeout: Optional[datetime] = None
    ) -> bool:
        """Attempt to acquire a resource for a task"""
        if resource_id in self._resource_locks:
            # Resource is locked, add to waiting list
            request = WaitingRequest(
                task_id=task_id,
                resource_id=resource_id,
                requested_at=datetime.now(datetime.timezone.utc),
                timeout=timeout
            )
            self._waiting_requests[resource_id].append(request)
            return False
        else:
            # Resource is available, acquire it
            lock = ResourceLock(
                resource_id=resource_id,
                holder_task_id=task_id,
                acquired_at=datetime.now(datetime.timezone.utc),
                timeout=timeout
            )
            self._resource_locks[resource_id] = lock
            return True

    async def release_resource(self, resource_id: str, task_id: str) -> bool:
        """Release a resource held by a task"""
        lock = self._resource_locks.get(resource_id)
        if lock and lock.holder_task_id == task_id:
            await self._release_resource(resource_id)

            # Process waiting requests
            waiting_list = self._waiting_requests.get(resource_id, [])
            if waiting_list:
                # Give resource to first waiter
                next_request = waiting_list.pop(0)
                await self.acquire_resource(next_request.task_id, resource_id, next_request.timeout)

                if not waiting_list:
                    del self._waiting_requests[resource_id]

            return True
        return False

    def register_deadlock_callback(self, callback: Callable) -> None:
        """Register callback for deadlock detection"""
        self._deadlock_callbacks.append(callback)

    def register_recovery_callback(self, callback: Callable) -> None:
        """Register callback for deadlock recovery"""
        self._recovery_callbacks.append(callback)

    def get_deadlock_statistics(self) -> Dict[str, Any]:
        """Get deadlock detection statistics"""
        total_incidents = len(self._deadlock_incidents)
        resolved_incidents = len([i for i in self._deadlock_incidents if i.resolved_at])

        # Count by type
        type_counts = defaultdict(int)
        for incident in self._deadlock_incidents:
            type_counts[incident.deadlock_type.value] += 1

        # Count by severity
        severity_counts = defaultdict(int)
        for incident in self._deadlock_incidents:
            severity_counts[incident.severity.value] += 1

        return {
            "total_incidents": total_incidents,
            "resolved_incidents": resolved_incidents,
            "resolution_rate": (resolved_incidents / total_incidents * 100) if total_incidents > 0 else 0,
            "active_locks": len(self._resource_locks),
            "waiting_requests": sum(len(reqs) for reqs in self._waiting_requests.values()),
            "incidents_by_type": dict(type_counts),
            "incidents_by_severity": dict(severity_counts),
            "detection_running": self._detection_running,
            "last_detection": self._last_detection_time.isoformat() if self._last_detection_time else None
        }

    def get_recent_incidents(self, hours: int = 24) -> List[DeadlockIncident]:
        """Get recent deadlock incidents"""
        cutoff_time = datetime.now(datetime.timezone.utc) - timedelta(hours=hours)
        return [
            incident for incident in self._deadlock_incidents
            if incident.detected_at > cutoff_time
        ]