"""
Nova Forge Resource-Aware Scheduling and Allocation System

Advanced resource management with intelligent allocation strategies, capacity planning,
and dynamic optimization for multi-agent workflow execution.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from collections import defaultdict, deque
import math

from ..workflows.workflow_models import AgentTask, ResourceRequirement


logger = logging.getLogger(__name__)


class ResourceType(Enum):
    """Types of resources that can be allocated"""
    CPU = "cpu"
    MEMORY = "memory"
    STORAGE = "storage"
    NETWORK = "network"
    GPU = "gpu"
    AGENT_SLOT = "agent_slot"
    DATABASE_CONNECTION = "db_connection"
    FILE_HANDLE = "file_handle"
    LICENSE = "license"
    CUSTOM = "custom"


class AllocationStrategy(Enum):
    """Resource allocation strategies"""
    FIRST_FIT = "first_fit"
    BEST_FIT = "best_fit"
    WORST_FIT = "worst_fit"
    NEXT_FIT = "next_fit"
    BUDDY_SYSTEM = "buddy_system"
    PROPORTIONAL = "proportional"
    PRIORITY_BASED = "priority_based"
    LOAD_BALANCED = "load_balanced"


class ResourceStatus(Enum):
    """Status of resource allocation"""
    AVAILABLE = "available"
    ALLOCATED = "allocated"
    RESERVED = "reserved"
    MAINTENANCE = "maintenance"
    FAILED = "failed"


@dataclass
class ResourcePool:
    """Represents a pool of allocatable resources"""
    pool_id: str
    resource_type: ResourceType
    total_capacity: int
    available_capacity: int
    reserved_capacity: int = 0
    allocation_unit: int = 1
    properties: Dict[str, Any] = field(default_factory=dict)
    location: Optional[str] = None
    cost_per_unit: float = 0.0
    maintenance_window: Optional[Tuple[datetime, datetime]] = None


@dataclass
class ResourceAllocation:
    """Represents an allocated resource"""
    allocation_id: str
    task_id: str
    resource_pool_id: str
    amount_allocated: int
    allocated_at: datetime
    expires_at: Optional[datetime] = None
    priority: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AllocationRequest:
    """Request for resource allocation"""
    request_id: str
    task_id: str
    resource_requirements: List[ResourceRequirement]
    priority: float = 1.0
    deadline: Optional[datetime] = None
    constraints: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class CapacityPlan:
    """Capacity planning forecast"""
    time_horizon: timedelta
    resource_type: ResourceType
    current_usage: float
    projected_usage: List[Tuple[datetime, float]]
    capacity_recommendations: Dict[str, Any]
    bottleneck_periods: List[Tuple[datetime, datetime]]


class ResourceAllocator:
    """
    Advanced resource allocation and capacity planning system.

    Features:
    - Multiple allocation strategies for optimal resource utilization
    - Dynamic capacity management with auto-scaling recommendations
    - Resource reservation and preemption capabilities
    - Comprehensive capacity planning and forecasting
    - Cost-aware allocation decisions
    - Maintenance window coordination
    """

    def __init__(self):
        # Resource management
        self._resource_pools: Dict[str, ResourcePool] = {}
        self._active_allocations: Dict[str, ResourceAllocation] = {}
        self._allocation_queue: deque = deque()

        # Allocation tracking
        self._allocation_history: List[ResourceAllocation] = []
        self._failed_requests: List[AllocationRequest] = []

        # Configuration
        self._default_strategy = AllocationStrategy.BEST_FIT
        self._allocation_timeout = 300  # 5 minutes
        self._reservation_timeout = 1800  # 30 minutes

        # Capacity planning
        self._usage_history: Dict[str, List[Tuple[datetime, float]]] = defaultdict(list)
        self._capacity_plans: Dict[str, CapacityPlan] = {}

        # Performance metrics
        self._allocation_latency: List[float] = []
        self._utilization_rates: Dict[str, float] = {}

    async def initialize_resource_pools(self, pool_configs: List[Dict[str, Any]]) -> None:
        """Initialize resource pools from configuration"""
        for config in pool_configs:
            pool = ResourcePool(
                pool_id=config["pool_id"],
                resource_type=ResourceType(config["resource_type"]),
                total_capacity=config["total_capacity"],
                available_capacity=config["total_capacity"],
                allocation_unit=config.get("allocation_unit", 1),
                properties=config.get("properties", {}),
                location=config.get("location"),
                cost_per_unit=config.get("cost_per_unit", 0.0)
            )
            self._resource_pools[pool.pool_id] = pool

        logger.info(f"Initialized {len(self._resource_pools)} resource pools")

    async def allocate_resources(
        self,
        task: AgentTask,
        priority: float = 1.0,
        deadline: Optional[datetime] = None,
        strategy: Optional[AllocationStrategy] = None
    ) -> Dict[str, ResourceAllocation]:
        """Allocate resources for a task"""

        start_time = datetime.now(datetime.timezone.utc)
        allocation_strategy = strategy or self._default_strategy

        try:
            # Create allocation request
            request = AllocationRequest(
                request_id=f"req_{task.id}_{int(start_time.timestamp())}",
                task_id=task.id,
                resource_requirements=task.resource_requirements,
                priority=priority,
                deadline=deadline
            )

            # Validate request
            if not await self._validate_allocation_request(request):
                raise ValueError(f"Invalid allocation request for task {task.id}")

            # Find optimal allocation
            allocations = await self._find_allocation(request, allocation_strategy)

            if not allocations:
                # Try alternative strategies
                for alt_strategy in AllocationStrategy:
                    if alt_strategy != allocation_strategy:
                        allocations = await self._find_allocation(request, alt_strategy)
                        if allocations:
                            logger.info(f"Found allocation using alternative strategy: {alt_strategy.value}")
                            break

            if not allocations:
                self._failed_requests.append(request)
                raise RuntimeError(f"Unable to allocate resources for task {task.id}")

            # Commit allocations
            committed_allocations = {}
            for resource_type, allocation in allocations.items():
                await self._commit_allocation(allocation)
                committed_allocations[resource_type] = allocation

            # Track performance
            allocation_time = (datetime.now(datetime.timezone.utc) - start_time).total_seconds()
            self._allocation_latency.append(allocation_time)

            logger.info(f"Allocated resources for task {task.id} in {allocation_time:.3f}s")
            return committed_allocations

        except Exception as e:
            logger.error(f"Resource allocation failed for task {task.id}: {e}")
            raise

    async def _validate_allocation_request(self, request: AllocationRequest) -> bool:
        """Validate resource allocation request"""
        if not request.resource_requirements:
            return False

        # Check if required resource types exist
        for requirement in request.resource_requirements:
            matching_pools = [
                pool for pool in self._resource_pools.values()
                if pool.resource_type.value == requirement.resource_type
            ]
            if not matching_pools:
                logger.warning(f"No pools available for resource type: {requirement.resource_type}")
                return False

        return True

    async def _find_allocation(
        self,
        request: AllocationRequest,
        strategy: AllocationStrategy
    ) -> Dict[str, ResourceAllocation]:
        """Find optimal resource allocation using specified strategy"""

        allocations = {}

        for requirement in request.resource_requirements:
            allocation = await self._allocate_single_resource(
                request,
                requirement,
                strategy
            )

            if allocation:
                allocations[requirement.resource_type] = allocation
            else:
                # Rollback any partial allocations
                for alloc in allocations.values():
                    await self._rollback_allocation(alloc)
                return {}

        return allocations

    async def _allocate_single_resource(
        self,
        request: AllocationRequest,
        requirement: ResourceRequirement,
        strategy: AllocationStrategy
    ) -> Optional[ResourceAllocation]:
        """Allocate a single resource using specified strategy"""

        # Find candidate pools
        candidate_pools = self._find_candidate_pools(requirement)

        if not candidate_pools:
            return None

        # Apply allocation strategy
        selected_pool = await self._select_pool(candidate_pools, requirement, strategy)

        if not selected_pool:
            return None

        # Check availability
        if selected_pool.available_capacity < requirement.amount:
            return None

        # Create allocation
        allocation = ResourceAllocation(
            allocation_id=f"alloc_{request.task_id}_{requirement.resource_type}_{int(datetime.now(datetime.timezone.utc).timestamp())}",
            task_id=request.task_id,
            resource_pool_id=selected_pool.pool_id,
            amount_allocated=requirement.amount,
            allocated_at=datetime.now(datetime.timezone.utc),
            priority=request.priority
        )

        return allocation

    def _find_candidate_pools(self, requirement: ResourceRequirement) -> List[ResourcePool]:
        """Find pools that can satisfy the resource requirement"""
        candidates = []

        for pool in self._resource_pools.values():
            if (pool.resource_type.value == requirement.resource_type and
                pool.available_capacity >= requirement.amount and
                pool.resource_type != ResourceStatus.MAINTENANCE):

                candidates.append(pool)

        return candidates

    async def _select_pool(
        self,
        candidate_pools: List[ResourcePool],
        requirement: ResourceRequirement,
        strategy: AllocationStrategy
    ) -> Optional[ResourcePool]:
        """Select optimal pool based on allocation strategy"""

        if not candidate_pools:
            return None

        if strategy == AllocationStrategy.FIRST_FIT:
            return candidate_pools[0]

        elif strategy == AllocationStrategy.BEST_FIT:
            # Find pool with smallest sufficient capacity
            best_pool = None
            min_waste = float('inf')

            for pool in candidate_pools:
                waste = pool.available_capacity - requirement.amount
                if waste < min_waste:
                    min_waste = waste
                    best_pool = pool

            return best_pool

        elif strategy == AllocationStrategy.WORST_FIT:
            # Find pool with largest available capacity
            return max(candidate_pools, key=lambda p: p.available_capacity)

        elif strategy == AllocationStrategy.PROPORTIONAL:
            # Select based on utilization ratio
            best_pool = None
            best_utilization = float('inf')

            for pool in candidate_pools:
                utilization = (pool.total_capacity - pool.available_capacity) / pool.total_capacity
                if utilization < best_utilization:
                    best_utilization = utilization
                    best_pool = pool

            return best_pool

        elif strategy == AllocationStrategy.PRIORITY_BASED:
            # Consider pool properties and priorities
            return await self._priority_based_selection(candidate_pools, requirement)

        elif strategy == AllocationStrategy.LOAD_BALANCED:
            # Balance load across pools
            return await self._load_balanced_selection(candidate_pools, requirement)

        else:
            return candidate_pools[0]

    async def _priority_based_selection(
        self,
        candidate_pools: List[ResourcePool],
        requirement: ResourceRequirement
    ) -> Optional[ResourcePool]:
        """Select pool based on priority scoring"""

        scored_pools = []

        for pool in candidate_pools:
            score = 0.0

            # Availability score
            availability_ratio = pool.available_capacity / pool.total_capacity
            score += availability_ratio * 3.0

            # Cost score (lower cost = higher score)
            if pool.cost_per_unit > 0:
                score += (1.0 / pool.cost_per_unit) * 2.0

            # Location preference
            if requirement.attributes.get("location") == pool.location:
                score += 1.0

            scored_pools.append((pool, score))

        # Return pool with highest score
        if scored_pools:
            return max(scored_pools, key=lambda x: x[1])[0]

        return None

    async def _load_balanced_selection(
        self,
        candidate_pools: List[ResourcePool],
        requirement: ResourceRequirement
    ) -> Optional[ResourcePool]:
        """Select pool for optimal load balancing"""

        # Calculate load scores
        pool_loads = {}
        for pool in candidate_pools:
            current_load = (pool.total_capacity - pool.available_capacity) / pool.total_capacity
            future_load = (pool.total_capacity - pool.available_capacity + requirement.amount) / pool.total_capacity
            load_increase = future_load - current_load

            pool_loads[pool.pool_id] = {
                "current_load": current_load,
                "future_load": future_load,
                "load_increase": load_increase
            }

        # Select pool with minimum load increase
        best_pool = min(candidate_pools, key=lambda p: pool_loads[p.pool_id]["load_increase"])
        return best_pool

    async def _commit_allocation(self, allocation: ResourceAllocation) -> None:
        """Commit resource allocation"""
        pool = self._resource_pools[allocation.resource_pool_id]

        # Update pool capacity
        pool.available_capacity -= allocation.amount_allocated

        # Record allocation
        self._active_allocations[allocation.allocation_id] = allocation
        self._allocation_history.append(allocation)

        # Update utilization tracking
        await self._update_utilization_tracking(pool)

        logger.debug(f"Committed allocation {allocation.allocation_id}")

    async def _rollback_allocation(self, allocation: ResourceAllocation) -> None:
        """Rollback a resource allocation"""
        if allocation.allocation_id in self._active_allocations:
            await self.release_resources(allocation.allocation_id)

    async def _update_utilization_tracking(self, pool: ResourcePool) -> None:
        """Update resource utilization tracking"""
        utilization = (pool.total_capacity - pool.available_capacity) / pool.total_capacity
        self._utilization_rates[pool.pool_id] = utilization

        # Store historical data
        self._usage_history[pool.pool_id].append((datetime.now(datetime.timezone.utc), utilization))

        # Trim old data (keep last 24 hours)
        cutoff_time = datetime.now(datetime.timezone.utc) - timedelta(hours=24)
        self._usage_history[pool.pool_id] = [
            (time, util) for time, util in self._usage_history[pool.pool_id]
            if time > cutoff_time
        ]

    async def release_resources(self, allocation_id: str) -> bool:
        """Release allocated resources"""
        if allocation_id not in self._active_allocations:
            return False

        allocation = self._active_allocations[allocation_id]
        pool = self._resource_pools[allocation.resource_pool_id]

        # Return capacity to pool
        pool.available_capacity += allocation.amount_allocated

        # Remove from active allocations
        del self._active_allocations[allocation_id]

        # Update utilization tracking
        await self._update_utilization_tracking(pool)

        logger.debug(f"Released allocation {allocation_id}")
        return True

    async def reserve_resources(
        self,
        task_id: str,
        resource_requirements: List[ResourceRequirement],
        reservation_duration: timedelta
    ) -> Dict[str, str]:
        """Reserve resources for future allocation"""

        reservations = {}
        expires_at = datetime.now(datetime.timezone.utc) + reservation_duration

        try:
            for requirement in resource_requirements:
                candidate_pools = self._find_candidate_pools(requirement)

                if candidate_pools:
                    selected_pool = candidate_pools[0]  # Simple selection for reservation

                    if selected_pool.available_capacity >= requirement.amount:
                        # Create reservation
                        reservation_id = f"res_{task_id}_{requirement.resource_type}_{int(datetime.now(datetime.timezone.utc).timestamp())}"

                        # Reserve capacity
                        selected_pool.available_capacity -= requirement.amount
                        selected_pool.reserved_capacity += requirement.amount

                        reservations[requirement.resource_type] = reservation_id

                        # Schedule cleanup
                        asyncio.create_task(
                            self._cleanup_reservation(reservation_id, selected_pool.pool_id, requirement.amount, expires_at)
                        )

            return reservations

        except Exception as e:
            # Rollback any partial reservations
            for resource_type in reservations:
                # Implementation would rollback reservations
                pass
            raise

    async def _cleanup_reservation(
        self,
        reservation_id: str,
        pool_id: str,
        amount: int,
        expires_at: datetime
    ) -> None:
        """Cleanup expired reservation"""
        # Wait until expiration
        wait_time = (expires_at - datetime.now(datetime.timezone.utc)).total_seconds()
        if wait_time > 0:
            await asyncio.sleep(wait_time)

        # Release reserved capacity
        if pool_id in self._resource_pools:
            pool = self._resource_pools[pool_id]
            pool.available_capacity += amount
            pool.reserved_capacity -= amount

            logger.debug(f"Cleaned up expired reservation {reservation_id}")

    async def generate_capacity_plan(
        self,
        resource_type: ResourceType,
        time_horizon: timedelta
    ) -> CapacityPlan:
        """Generate capacity planning forecast"""

        # Collect usage data
        current_time = datetime.now(datetime.timezone.utc)
        usage_data = []

        for pool in self._resource_pools.values():
            if pool.resource_type == resource_type:
                history = self._usage_history.get(pool.pool_id, [])
                usage_data.extend(history)

        if not usage_data:
            # No historical data, return basic plan
            return CapacityPlan(
                time_horizon=time_horizon,
                resource_type=resource_type,
                current_usage=0.0,
                projected_usage=[],
                capacity_recommendations={},
                bottleneck_periods=[]
            )

        # Calculate current usage
        recent_usage = [util for time, util in usage_data if (current_time - time).total_seconds() < 3600]
        current_usage = sum(recent_usage) / len(recent_usage) if recent_usage else 0.0

        # Project future usage (simple linear regression)
        projected_usage = await self._project_usage(usage_data, time_horizon)

        # Identify bottleneck periods
        bottleneck_periods = await self._identify_bottlenecks(projected_usage)

        # Generate recommendations
        recommendations = await self._generate_capacity_recommendations(
            resource_type,
            current_usage,
            projected_usage,
            bottleneck_periods
        )

        plan = CapacityPlan(
            time_horizon=time_horizon,
            resource_type=resource_type,
            current_usage=current_usage,
            projected_usage=projected_usage,
            capacity_recommendations=recommendations,
            bottleneck_periods=bottleneck_periods
        )

        self._capacity_plans[resource_type.value] = plan
        return plan

    async def _project_usage(
        self,
        usage_data: List[Tuple[datetime, float]],
        time_horizon: timedelta
    ) -> List[Tuple[datetime, float]]:
        """Project future resource usage"""

        if len(usage_data) < 2:
            return []

        # Simple linear projection
        projections = []
        current_time = datetime.now(datetime.timezone.utc)
        projection_steps = 24  # 24 hour intervals

        # Calculate trend
        recent_data = usage_data[-min(len(usage_data), 168):]  # Last week
        if len(recent_data) >= 2:
            x_values = [(time - recent_data[0][0]).total_seconds() for time, _ in recent_data]
            y_values = [util for _, util in recent_data]

            # Simple linear regression
            n = len(x_values)
            sum_x = sum(x_values)
            sum_y = sum(y_values)
            sum_xy = sum(x * y for x, y in zip(x_values, y_values))
            sum_x2 = sum(x * x for x in x_values)

            if n * sum_x2 - sum_x * sum_x != 0:
                slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
                intercept = (sum_y - slope * sum_x) / n

                # Generate projections
                step_size = time_horizon.total_seconds() / projection_steps
                for i in range(projection_steps):
                    future_time = current_time + timedelta(seconds=i * step_size)
                    time_offset = (future_time - recent_data[0][0]).total_seconds()
                    projected_usage = max(0.0, min(1.0, slope * time_offset + intercept))
                    projections.append((future_time, projected_usage))

        return projections

    async def _identify_bottlenecks(
        self,
        projected_usage: List[Tuple[datetime, float]]
    ) -> List[Tuple[datetime, datetime]]:
        """Identify periods of resource bottlenecks"""

        bottlenecks = []
        bottleneck_threshold = 0.9  # 90% utilization

        bottleneck_start = None
        for time, usage in projected_usage:
            if usage > bottleneck_threshold:
                if bottleneck_start is None:
                    bottleneck_start = time
            else:
                if bottleneck_start is not None:
                    bottlenecks.append((bottleneck_start, time))
                    bottleneck_start = None

        # Close any open bottleneck period
        if bottleneck_start is not None and projected_usage:
            bottlenecks.append((bottleneck_start, projected_usage[-1][0]))

        return bottlenecks

    async def _generate_capacity_recommendations(
        self,
        resource_type: ResourceType,
        current_usage: float,
        projected_usage: List[Tuple[datetime, float]],
        bottleneck_periods: List[Tuple[datetime, datetime]]
    ) -> Dict[str, Any]:
        """Generate capacity recommendations"""

        recommendations = {
            "scale_up_needed": False,
            "scale_down_opportunity": False,
            "recommended_capacity_change": 0,
            "cost_impact": 0.0,
            "urgency": "low"
        }

        if not projected_usage:
            return recommendations

        # Check for scale up needs
        max_projected_usage = max(usage for _, usage in projected_usage)
        if max_projected_usage > 0.8:
            recommendations["scale_up_needed"] = True
            recommendations["recommended_capacity_change"] = math.ceil((max_projected_usage - 0.7) * 100)
            recommendations["urgency"] = "high" if max_projected_usage > 0.95 else "medium"

        # Check for scale down opportunities
        avg_projected_usage = sum(usage for _, usage in projected_usage) / len(projected_usage)
        if avg_projected_usage < 0.3 and not bottleneck_periods:
            recommendations["scale_down_opportunity"] = True
            recommendations["recommended_capacity_change"] = -math.floor((0.5 - avg_projected_usage) * 100)

        # Estimate cost impact
        current_pools = [p for p in self._resource_pools.values() if p.resource_type == resource_type]
        if current_pools:
            avg_cost = sum(p.cost_per_unit for p in current_pools) / len(current_pools)
            recommendations["cost_impact"] = abs(recommendations["recommended_capacity_change"]) * avg_cost

        return recommendations

    def get_allocation_statistics(self) -> Dict[str, Any]:
        """Get resource allocation statistics"""
        total_allocations = len(self._allocation_history)
        active_allocations = len(self._active_allocations)
        failed_requests = len(self._failed_requests)

        # Calculate average allocation latency
        avg_latency = sum(self._allocation_latency) / len(self._allocation_latency) if self._allocation_latency else 0

        # Calculate utilization by pool
        pool_utilization = {}
        for pool_id, pool in self._resource_pools.items():
            utilization = (pool.total_capacity - pool.available_capacity) / pool.total_capacity
            pool_utilization[pool_id] = {
                "utilization": utilization,
                "total_capacity": pool.total_capacity,
                "available_capacity": pool.available_capacity,
                "resource_type": pool.resource_type.value
            }

        return {
            "total_allocations": total_allocations,
            "active_allocations": active_allocations,
            "failed_requests": failed_requests,
            "success_rate": (total_allocations / (total_allocations + failed_requests) * 100) if (total_allocations + failed_requests) > 0 else 0,
            "average_allocation_latency_ms": avg_latency * 1000,
            "pool_utilization": pool_utilization,
            "capacity_plans": len(self._capacity_plans)
        }

    async def optimize_allocations(self) -> Dict[str, Any]:
        """Optimize current resource allocations"""
        optimization_results = {
            "reallocations_performed": 0,
            "capacity_freed": 0,
            "efficiency_improvement": 0.0
        }

        # Identify inefficient allocations
        candidates_for_reallocation = []

        for allocation_id, allocation in self._active_allocations.items():
            pool = self._resource_pools[allocation.resource_pool_id]

            # Check if allocation could be moved to a more efficient pool
            better_pools = [
                p for p in self._resource_pools.values()
                if (p.resource_type == pool.resource_type and
                    p.pool_id != pool.pool_id and
                    p.available_capacity >= allocation.amount_allocated and
                    p.cost_per_unit < pool.cost_per_unit)
            ]

            if better_pools:
                candidates_for_reallocation.append((allocation, better_pools[0]))

        # Perform reallocations
        for allocation, target_pool in candidates_for_reallocation:
            try:
                # Create new allocation
                new_allocation = ResourceAllocation(
                    allocation_id=f"opt_{allocation.allocation_id}",
                    task_id=allocation.task_id,
                    resource_pool_id=target_pool.pool_id,
                    amount_allocated=allocation.amount_allocated,
                    allocated_at=datetime.now(datetime.timezone.utc),
                    priority=allocation.priority
                )

                # Commit new allocation
                await self._commit_allocation(new_allocation)

                # Release old allocation
                await self.release_resources(allocation.allocation_id)

                optimization_results["reallocations_performed"] += 1

            except Exception as e:
                logger.error(f"Failed to optimize allocation {allocation.allocation_id}: {e}")

        return optimization_results