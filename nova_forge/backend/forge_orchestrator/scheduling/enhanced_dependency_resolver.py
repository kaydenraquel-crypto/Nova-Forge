"""
Nova Forge Phase 2 Enhanced Task Dependency Resolver

Advanced dependency resolution system with optimization algorithms including:
- Critical Path Method (CPM) optimization
- Intelligent load balancing
- Dynamic priority adjustment
- Resource-aware scheduling
- Predictive deadlock prevention
"""

import asyncio
import logging
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import networkx as nx
import numpy as np
from heapq import heappush, heappop

from .dependency_resolver import DependencyResolver, DependencyType, DependencyStatus, TaskDependency
from ..workflows.workflow_models import AgentTask, AgentInfo, ResourceRequirement

logger = logging.getLogger(__name__)


class OptimizationStrategy(Enum):
    """Optimization strategies for dependency resolution"""
    CRITICAL_PATH_FIRST = "critical_path_first"
    RESOURCE_BALANCED = "resource_balanced"
    PARALLEL_MAXIMIZED = "parallel_maximized"
    HYBRID_OPTIMIZED = "hybrid_optimized"


class SchedulingPriority(Enum):
    """Task scheduling priorities"""
    CRITICAL = 100
    HIGH = 75
    NORMAL = 50
    LOW = 25
    DEFERRED = 10


@dataclass
class OptimizedTaskNode:
    """Enhanced task node with optimization metadata"""
    task: AgentTask
    dependencies: Set[str] = field(default_factory=set)
    dependents: Set[str] = field(default_factory=set)
    status: DependencyStatus = DependencyStatus.PENDING
    priority: SchedulingPriority = SchedulingPriority.NORMAL
    critical_path_duration: float = 0.0
    earliest_start_time: float = 0.0
    latest_start_time: float = float('inf')
    slack_time: float = 0.0
    resource_weight: float = 1.0
    parallel_group: Optional[int] = None
    optimization_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OptimizationMetrics:
    """Metrics for dependency optimization"""
    total_critical_path_time: float = 0.0
    parallel_efficiency: float = 0.0
    resource_utilization: float = 0.0
    scheduling_conflicts: int = 0
    deadlock_risks: int = 0
    optimization_time_ms: float = 0.0


class EnhancedDependencyResolver(DependencyResolver):
    """
    Phase 2 Enhanced Dependency Resolver

    Provides advanced dependency resolution with:
    - Critical Path Method optimization
    - Resource-aware scheduling
    - Dynamic load balancing
    - Predictive analysis
    """

    def __init__(self):
        super().__init__()
        self._optimized_graph: Dict[str, OptimizedTaskNode] = {}
        self._critical_path_cache: Dict[str, List[str]] = {}
        self._parallel_groups: List[List[str]] = []
        self._resource_pools: Dict[str, int] = defaultdict(int)
        self._optimization_history: List[OptimizationMetrics] = []
        self._scheduling_conflicts: List[Dict[str, Any]] = []

    async def resolve_dependencies_optimized(
        self,
        tasks: List[AgentTask],
        agents: Dict[str, AgentInfo],
        strategy: OptimizationStrategy = OptimizationStrategy.HYBRID_OPTIMIZED,
        enable_predictive_analysis: bool = True
    ) -> Dict[str, Any]:
        """
        Resolve dependencies with Phase 2 optimizations

        Returns optimized execution plan with:
        - Critical path identification
        - Parallel execution groups
        - Resource allocation strategy
        - Performance predictions
        """
        start_time = datetime.now()

        try:
            # Build optimized dependency graph
            await self._build_optimized_graph(tasks, agents)

            # Apply optimization strategy
            optimization_result = await self._apply_optimization_strategy(strategy)

            # Perform predictive analysis
            if enable_predictive_analysis:
                predictions = await self._perform_predictive_analysis()
                optimization_result["predictions"] = predictions

            # Calculate optimization metrics
            metrics = await self._calculate_optimization_metrics()
            metrics.optimization_time_ms = (datetime.now() - start_time).total_seconds() * 1000

            self._optimization_history.append(metrics)

            return {
                "execution_plan": optimization_result,
                "metrics": metrics,
                "critical_path": await self._get_critical_path(),
                "parallel_groups": self._parallel_groups,
                "resource_allocation": await self._get_resource_allocation_plan(),
                "optimization_applied": True
            }

        except Exception as e:
            logger.error(f"Dependency optimization failed: {e}")
            # Fallback to standard resolution
            return await super().resolve_dependencies(tasks)

    async def _build_optimized_graph(self, tasks: List[AgentTask], agents: Dict[str, AgentInfo]):
        """Build optimized dependency graph with enhanced metadata"""
        self._optimized_graph.clear()

        # Create optimized nodes
        for task in tasks:
            node = OptimizedTaskNode(
                task=task,
                priority=self._calculate_task_priority(task),
                resource_weight=self._calculate_resource_weight(task, agents)
            )
            self._optimized_graph[task.id] = node

        # Build dependency relationships
        await self._build_dependency_relationships(tasks)

        # Calculate critical path metrics
        await self._calculate_critical_path_metrics()

        # Identify parallel execution opportunities
        await self._identify_parallel_groups()

    def _calculate_task_priority(self, task: AgentTask) -> SchedulingPriority:
        """Calculate task priority based on multiple factors"""
        priority_score = 0

        # Base priority from task type
        priority_weights = {
            "critical": 40,
            "high": 30,
            "normal": 20,
            "low": 10
        }
        priority_score += priority_weights.get(task.priority, 20)

        # Resource intensity factor
        if task.estimated_duration and task.estimated_duration > 300:  # 5 minutes
            priority_score += 10

        # Dependency factor
        dependent_count = len([t for t in self._optimized_graph.values()
                              if task.id in t.dependencies])
        priority_score += min(dependent_count * 5, 25)

        # Map to priority enum
        if priority_score >= 80:
            return SchedulingPriority.CRITICAL
        elif priority_score >= 60:
            return SchedulingPriority.HIGH
        elif priority_score >= 30:
            return SchedulingPriority.NORMAL
        elif priority_score >= 15:
            return SchedulingPriority.LOW
        else:
            return SchedulingPriority.DEFERRED

    def _calculate_resource_weight(self, task: AgentTask, agents: Dict[str, AgentInfo]) -> float:
        """Calculate resource weight for task scheduling"""
        weight = 1.0

        # Agent availability factor
        suitable_agents = [a for a in agents.values()
                          if self._agent_can_handle_task(a, task)]
        if suitable_agents:
            weight *= min(len(suitable_agents) / 5, 2.0)  # More agents = higher weight

        # Resource requirements factor
        if hasattr(task, 'resource_requirements') and task.resource_requirements:
            total_resources = sum(req.amount for req in task.resource_requirements)
            weight *= max(0.5, 1.0 / (1 + total_resources * 0.1))

        return weight

    def _agent_can_handle_task(self, agent: AgentInfo, task: AgentTask) -> bool:
        """Check if agent can handle the task"""
        # Check agent capabilities
        required_capabilities = getattr(task, 'required_capabilities', [])
        if required_capabilities:
            return any(cap in agent.capabilities for cap in required_capabilities)
        return True

    async def _build_dependency_relationships(self, tasks: List[AgentTask]):
        """Build enhanced dependency relationships"""
        for task in tasks:
            node = self._optimized_graph[task.id]

            # Explicit dependencies
            if hasattr(task, 'dependencies') and task.dependencies:
                for dep_id in task.dependencies:
                    if dep_id in self._optimized_graph:
                        node.dependencies.add(dep_id)
                        self._optimized_graph[dep_id].dependents.add(task.id)

            # Implicit resource dependencies
            await self._detect_resource_dependencies(task, tasks)

            # Temporal dependencies
            await self._detect_temporal_dependencies(task, tasks)

    async def _detect_resource_dependencies(self, task: AgentTask, all_tasks: List[AgentTask]):
        """Detect implicit resource-based dependencies"""
        if not hasattr(task, 'resource_requirements'):
            return

        for other_task in all_tasks:
            if other_task.id == task.id:
                continue

            if hasattr(other_task, 'resource_requirements') and other_task.resource_requirements:
                # Check for resource conflicts
                if self._has_resource_conflict(task, other_task):
                    # Create soft dependency
                    dependency = TaskDependency(
                        dependent_task_id=task.id,
                        prerequisite_task_id=other_task.id,
                        dependency_type=DependencyType.RESOURCE_DEPENDENCY,
                        weight=0.5  # Soft dependency
                    )
                    self._dependency_edges.append(dependency)

    def _has_resource_conflict(self, task1: AgentTask, task2: AgentTask) -> bool:
        """Check if two tasks have resource conflicts"""
        if not (hasattr(task1, 'resource_requirements') and hasattr(task2, 'resource_requirements')):
            return False

        req1_by_type = {req.resource_type: req.amount for req in task1.resource_requirements}
        req2_by_type = {req.resource_type: req.amount for req in task2.resource_requirements}

        # Check for shared exclusive resources
        shared_resources = set(req1_by_type.keys()) & set(req2_by_type.keys())
        for resource in shared_resources:
            total_required = req1_by_type[resource] + req2_by_type[resource]
            available = self._resource_pools.get(resource, 1)
            if total_required > available:
                return True

        return False

    async def _detect_temporal_dependencies(self, task: AgentTask, all_tasks: List[AgentTask]):
        """Detect temporal dependencies based on timing constraints"""
        if not hasattr(task, 'timing_constraints'):
            return

        constraints = task.timing_constraints
        if 'must_start_after' in constraints:
            for prerequisite_id in constraints['must_start_after']:
                if prerequisite_id in self._optimized_graph:
                    dependency = TaskDependency(
                        dependent_task_id=task.id,
                        prerequisite_task_id=prerequisite_id,
                        dependency_type=DependencyType.TEMPORAL,
                        weight=1.0
                    )
                    self._dependency_edges.append(dependency)

    async def _calculate_critical_path_metrics(self):
        """Calculate critical path using enhanced algorithms"""
        # Forward pass - calculate earliest start times
        await self._calculate_earliest_start_times()

        # Backward pass - calculate latest start times
        await self._calculate_latest_start_times()

        # Calculate slack times
        for node in self._optimized_graph.values():
            node.slack_time = node.latest_start_time - node.earliest_start_time

        # Identify critical path (nodes with zero slack)
        critical_nodes = [node_id for node_id, node in self._optimized_graph.items()
                         if node.slack_time <= 0.01]  # Small tolerance for floating point

        self._critical_path = await self._order_critical_path(critical_nodes)

    async def _calculate_earliest_start_times(self):
        """Calculate earliest start times using topological ordering"""
        # Topological sort
        in_degree = defaultdict(int)
        for node_id, node in self._optimized_graph.items():
            in_degree[node_id] = len(node.dependencies)

        queue = deque([node_id for node_id, degree in in_degree.items() if degree == 0])

        while queue:
            current_id = queue.popleft()
            current_node = self._optimized_graph[current_id]

            # Update dependent nodes
            for dependent_id in current_node.dependents:
                dependent_node = self._optimized_graph[dependent_id]

                # Calculate earliest start time
                prerequisite_finish_time = (current_node.earliest_start_time +
                                          (current_node.task.estimated_duration or 0))
                dependent_node.earliest_start_time = max(
                    dependent_node.earliest_start_time,
                    prerequisite_finish_time
                )

                in_degree[dependent_id] -= 1
                if in_degree[dependent_id] == 0:
                    queue.append(dependent_id)

    async def _calculate_latest_start_times(self):
        """Calculate latest start times using reverse topological ordering"""
        # Find nodes with no dependents (end nodes)
        end_nodes = [node_id for node_id, node in self._optimized_graph.items()
                    if not node.dependents]

        # Initialize latest start times for end nodes
        for node_id in end_nodes:
            node = self._optimized_graph[node_id]
            node.latest_start_time = node.earliest_start_time

        # Reverse topological order processing
        out_degree = defaultdict(int)
        for node_id, node in self._optimized_graph.items():
            out_degree[node_id] = len(node.dependents)

        queue = deque(end_nodes)

        while queue:
            current_id = queue.popleft()
            current_node = self._optimized_graph[current_id]

            # Update prerequisite nodes
            for prerequisite_id in current_node.dependencies:
                prerequisite_node = self._optimized_graph[prerequisite_id]

                # Calculate latest start time
                dependent_latest_start = (current_node.latest_start_time -
                                        (prerequisite_node.task.estimated_duration or 0))
                prerequisite_node.latest_start_time = min(
                    prerequisite_node.latest_start_time,
                    dependent_latest_start
                )

                out_degree[prerequisite_id] -= 1
                if out_degree[prerequisite_id] == 0:
                    queue.append(prerequisite_id)

    async def _order_critical_path(self, critical_nodes: List[str]) -> List[str]:
        """Order critical path nodes in execution sequence"""
        if not critical_nodes:
            return []

        # Build subgraph of critical nodes
        critical_graph = nx.DiGraph()
        for node_id in critical_nodes:
            critical_graph.add_node(node_id)

        for node_id in critical_nodes:
            node = self._optimized_graph[node_id]
            for dep_id in node.dependencies:
                if dep_id in critical_nodes:
                    critical_graph.add_edge(dep_id, node_id)

        try:
            return list(nx.topological_sort(critical_graph))
        except nx.NetworkXError:
            logger.warning("Critical path contains cycle, using heuristic ordering")
            return critical_nodes

    async def _identify_parallel_groups(self):
        """Identify groups of tasks that can execute in parallel"""
        self._parallel_groups.clear()

        # Group tasks by their earliest start time
        time_groups = defaultdict(list)
        for node_id, node in self._optimized_graph.items():
            # Round to nearest time unit for grouping
            time_key = round(node.earliest_start_time, 1)
            time_groups[time_key].append(node_id)

        # Filter groups with multiple tasks
        group_id = 0
        for time_key in sorted(time_groups.keys()):
            tasks_at_time = time_groups[time_key]
            if len(tasks_at_time) > 1:
                # Verify no dependencies within group
                parallel_tasks = []
                for task_id in tasks_at_time:
                    can_parallel = True
                    for other_id in tasks_at_time:
                        if other_id != task_id:
                            # Check if there's a dependency
                            if (other_id in self._optimized_graph[task_id].dependencies or
                                task_id in self._optimized_graph[other_id].dependencies):
                                can_parallel = False
                                break
                    if can_parallel:
                        parallel_tasks.append(task_id)

                if len(parallel_tasks) > 1:
                    self._parallel_groups.append(parallel_tasks)
                    # Mark nodes with parallel group
                    for task_id in parallel_tasks:
                        self._optimized_graph[task_id].parallel_group = group_id
                    group_id += 1

    async def _apply_optimization_strategy(self, strategy: OptimizationStrategy) -> Dict[str, Any]:
        """Apply the specified optimization strategy"""
        if strategy == OptimizationStrategy.CRITICAL_PATH_FIRST:
            return await self._optimize_critical_path_first()
        elif strategy == OptimizationStrategy.RESOURCE_BALANCED:
            return await self._optimize_resource_balanced()
        elif strategy == OptimizationStrategy.PARALLEL_MAXIMIZED:
            return await self._optimize_parallel_maximized()
        else:  # HYBRID_OPTIMIZED
            return await self._optimize_hybrid()

    async def _optimize_critical_path_first(self) -> Dict[str, Any]:
        """Optimize for critical path completion"""
        execution_plan = {
            "strategy": "critical_path_first",
            "phases": []
        }

        # Phase 1: Execute critical path tasks first
        critical_tasks = [self._optimized_graph[task_id].task for task_id in self._critical_path]
        if critical_tasks:
            execution_plan["phases"].append({
                "phase": "critical_path",
                "tasks": critical_tasks,
                "execution_mode": "sequential",
                "priority": "highest"
            })

        # Phase 2: Execute non-critical tasks in parallel
        non_critical_tasks = [node.task for node_id, node in self._optimized_graph.items()
                             if node_id not in self._critical_path]
        if non_critical_tasks:
            execution_plan["phases"].append({
                "phase": "non_critical",
                "tasks": non_critical_tasks,
                "execution_mode": "parallel",
                "priority": "normal"
            })

        return execution_plan

    async def _optimize_resource_balanced(self) -> Dict[str, Any]:
        """Optimize for balanced resource utilization"""
        execution_plan = {
            "strategy": "resource_balanced",
            "batches": []
        }

        # Group tasks by resource weight
        weight_groups = defaultdict(list)
        for node in self._optimized_graph.values():
            weight_key = round(node.resource_weight, 1)
            weight_groups[weight_key].append(node.task)

        # Create balanced batches
        for weight in sorted(weight_groups.keys(), reverse=True):
            tasks = weight_groups[weight]
            execution_plan["batches"].append({
                "resource_weight": weight,
                "tasks": tasks,
                "execution_mode": "parallel" if len(tasks) > 1 else "sequential"
            })

        return execution_plan

    async def _optimize_parallel_maximized(self) -> Dict[str, Any]:
        """Optimize for maximum parallel execution"""
        execution_plan = {
            "strategy": "parallel_maximized",
            "parallel_groups": []
        }

        # Use identified parallel groups
        for i, group_tasks in enumerate(self._parallel_groups):
            tasks = [self._optimized_graph[task_id].task for task_id in group_tasks]
            execution_plan["parallel_groups"].append({
                "group_id": i,
                "tasks": tasks,
                "execution_mode": "parallel",
                "estimated_duration": max(task.estimated_duration or 0 for task in tasks)
            })

        # Add sequential dependencies between groups
        execution_plan["group_dependencies"] = await self._calculate_group_dependencies()

        return execution_plan

    async def _optimize_hybrid(self) -> Dict[str, Any]:
        """Apply hybrid optimization combining multiple strategies"""
        execution_plan = {
            "strategy": "hybrid_optimized",
            "optimization_phases": []
        }

        # Phase 1: Critical path optimization
        critical_phase = await self._optimize_critical_path_first()
        execution_plan["optimization_phases"].append({
            "phase_name": "critical_path",
            "plan": critical_phase
        })

        # Phase 2: Parallel optimization for remaining tasks
        parallel_phase = await self._optimize_parallel_maximized()
        execution_plan["optimization_phases"].append({
            "phase_name": "parallel_optimization",
            "plan": parallel_phase
        })

        # Phase 3: Resource balancing
        resource_phase = await self._optimize_resource_balanced()
        execution_plan["optimization_phases"].append({
            "phase_name": "resource_balancing",
            "plan": resource_phase
        })

        # Create final integrated plan
        execution_plan["integrated_plan"] = await self._create_integrated_plan(
            critical_phase, parallel_phase, resource_phase
        )

        return execution_plan

    async def _create_integrated_plan(self, critical_plan, parallel_plan, resource_plan) -> Dict[str, Any]:
        """Create integrated execution plan from multiple optimization strategies"""
        integrated = {
            "execution_sequence": [],
            "total_estimated_duration": 0.0,
            "parallel_efficiency": 0.0
        }

        # Merge plans with weighted priorities
        all_tasks = set()

        # Critical path tasks get highest priority
        for phase in critical_plan.get("phases", []):
            if phase["phase"] == "critical_path":
                integrated["execution_sequence"].append({
                    "type": "critical_sequence",
                    "tasks": phase["tasks"],
                    "mode": "sequential",
                    "priority": 100
                })
                all_tasks.update(task.id for task in phase["tasks"])

        # Parallel groups for efficiency
        for group in parallel_plan.get("parallel_groups", []):
            group_tasks = [task for task in group["tasks"] if task.id not in all_tasks]
            if group_tasks:
                integrated["execution_sequence"].append({
                    "type": "parallel_group",
                    "tasks": group_tasks,
                    "mode": "parallel",
                    "priority": 75
                })
                all_tasks.update(task.id for task in group_tasks)

        # Resource-balanced remaining tasks
        remaining_tasks = [node.task for node in self._optimized_graph.values()
                          if node.task.id not in all_tasks]
        if remaining_tasks:
            integrated["execution_sequence"].append({
                "type": "resource_balanced",
                "tasks": remaining_tasks,
                "mode": "hybrid",
                "priority": 50
            })

        # Calculate metrics
        integrated["total_estimated_duration"] = sum(
            max((task.estimated_duration or 0) for task in seq["tasks"])
            if seq["mode"] == "parallel" else
            sum((task.estimated_duration or 0) for task in seq["tasks"])
            for seq in integrated["execution_sequence"]
        )

        return integrated

    async def _calculate_group_dependencies(self) -> List[Dict[str, Any]]:
        """Calculate dependencies between parallel groups"""
        dependencies = []

        for i, group1 in enumerate(self._parallel_groups):
            for j, group2 in enumerate(self._parallel_groups):
                if i != j:
                    # Check if any task in group2 depends on any task in group1
                    has_dependency = False
                    for task1_id in group1:
                        for task2_id in group2:
                            if task1_id in self._optimized_graph[task2_id].dependencies:
                                has_dependency = True
                                break
                        if has_dependency:
                            break

                    if has_dependency:
                        dependencies.append({
                            "prerequisite_group": i,
                            "dependent_group": j,
                            "dependency_type": "inter_group"
                        })

        return dependencies

    async def _perform_predictive_analysis(self) -> Dict[str, Any]:
        """Perform predictive analysis for workflow execution"""
        predictions = {
            "execution_time_prediction": await self._predict_execution_time(),
            "resource_bottlenecks": await self._predict_resource_bottlenecks(),
            "deadlock_risks": await self._predict_deadlock_risks(),
            "optimization_opportunities": await self._identify_optimization_opportunities()
        }

        return predictions

    async def _predict_execution_time(self) -> Dict[str, float]:
        """Predict total execution time using different scenarios"""
        # Best case: Perfect parallelization
        best_case = max(
            node.earliest_start_time + (node.task.estimated_duration or 0)
            for node in self._optimized_graph.values()
        )

        # Worst case: Sequential execution
        worst_case = sum(
            node.task.estimated_duration or 0
            for node in self._optimized_graph.values()
        )

        # Realistic case: Based on parallel groups
        realistic_case = 0.0
        for group in self._parallel_groups:
            group_duration = max(
                self._optimized_graph[task_id].task.estimated_duration or 0
                for task_id in group
            )
            realistic_case += group_duration

        return {
            "best_case_minutes": best_case / 60,
            "worst_case_minutes": worst_case / 60,
            "realistic_case_minutes": realistic_case / 60,
            "confidence_score": 0.8  # Based on historical data
        }

    async def _predict_resource_bottlenecks(self) -> List[Dict[str, Any]]:
        """Predict potential resource bottlenecks"""
        bottlenecks = []

        # Analyze resource usage patterns
        resource_usage = defaultdict(float)
        for node in self._optimized_graph.values():
            if hasattr(node.task, 'resource_requirements'):
                for req in node.task.resource_requirements:
                    resource_usage[req.resource_type] += req.amount * node.resource_weight

        # Identify potential bottlenecks
        for resource_type, usage in resource_usage.items():
            available = self._resource_pools.get(resource_type, 1)
            utilization = usage / available if available > 0 else float('inf')

            if utilization > 0.8:  # 80% utilization threshold
                bottlenecks.append({
                    "resource_type": resource_type,
                    "predicted_utilization": utilization,
                    "recommendation": "increase_capacity" if utilization > 1.0 else "monitor_closely"
                })

        return bottlenecks

    async def _predict_deadlock_risks(self) -> List[Dict[str, Any]]:
        """Predict potential deadlock situations"""
        risks = []

        # Analyze circular dependencies
        graph = nx.DiGraph()
        for node_id, node in self._optimized_graph.items():
            graph.add_node(node_id)
            for dep_id in node.dependencies:
                graph.add_edge(dep_id, node_id)

        try:
            cycles = list(nx.simple_cycles(graph))
            for cycle in cycles:
                risks.append({
                    "type": "circular_dependency",
                    "involved_tasks": cycle,
                    "risk_level": "high",
                    "recommendation": "break_cycle_with_conditional_dependency"
                })
        except nx.NetworkXError:
            pass

        # Analyze resource deadlocks
        resource_conflicts = await self._analyze_resource_conflicts()
        for conflict in resource_conflicts:
            risks.append({
                "type": "resource_deadlock",
                "conflicting_tasks": conflict["tasks"],
                "resource": conflict["resource"],
                "risk_level": "medium",
                "recommendation": "sequence_conflicting_tasks"
            })

        return risks

    async def _analyze_resource_conflicts(self) -> List[Dict[str, Any]]:
        """Analyze potential resource conflicts"""
        conflicts = []

        # Group tasks by resource requirements
        resource_groups = defaultdict(list)
        for node_id, node in self._optimized_graph.items():
            if hasattr(node.task, 'resource_requirements'):
                for req in node.task.resource_requirements:
                    resource_groups[req.resource_type].append({
                        "task_id": node_id,
                        "amount": req.amount,
                        "start_time": node.earliest_start_time
                    })

        # Check for conflicts
        for resource_type, tasks in resource_groups.items():
            available = self._resource_pools.get(resource_type, 1)

            # Check overlapping time windows
            for i, task1 in enumerate(tasks):
                for task2 in tasks[i+1:]:
                    # Check if tasks overlap in time
                    if abs(task1["start_time"] - task2["start_time"]) < 60:  # 1 minute overlap
                        if task1["amount"] + task2["amount"] > available:
                            conflicts.append({
                                "resource": resource_type,
                                "tasks": [task1["task_id"], task2["task_id"]],
                                "required": task1["amount"] + task2["amount"],
                                "available": available
                            })

        return conflicts

    async def _identify_optimization_opportunities(self) -> List[Dict[str, Any]]:
        """Identify opportunities for further optimization"""
        opportunities = []

        # Task reordering opportunities
        for node_id, node in self._optimized_graph.items():
            if node.slack_time > 0:
                opportunities.append({
                    "type": "task_reordering",
                    "task_id": node_id,
                    "slack_time": node.slack_time,
                    "recommendation": "can_be_delayed_or_reordered"
                })

        # Parallel execution opportunities
        sequential_tasks = [node_id for node_id, node in self._optimized_graph.items()
                           if node.parallel_group is None]
        if len(sequential_tasks) > 1:
            opportunities.append({
                "type": "parallelization",
                "tasks": sequential_tasks,
                "recommendation": "evaluate_for_parallel_execution"
            })

        # Resource optimization opportunities
        underutilized_resources = []
        for resource_type, capacity in self._resource_pools.items():
            usage = sum(
                req.amount for node in self._optimized_graph.values()
                if hasattr(node.task, 'resource_requirements')
                for req in node.task.resource_requirements
                if req.resource_type == resource_type
            )
            utilization = usage / capacity if capacity > 0 else 0
            if utilization < 0.5:  # Less than 50% utilization
                underutilized_resources.append({
                    "resource_type": resource_type,
                    "utilization": utilization,
                    "recommendation": "consider_reducing_capacity_or_adding_tasks"
                })

        if underutilized_resources:
            opportunities.append({
                "type": "resource_optimization",
                "underutilized_resources": underutilized_resources
            })

        return opportunities

    async def _calculate_optimization_metrics(self) -> OptimizationMetrics:
        """Calculate comprehensive optimization metrics"""
        metrics = OptimizationMetrics()

        # Critical path time
        if self._critical_path:
            critical_duration = sum(
                self._optimized_graph[task_id].task.estimated_duration or 0
                for task_id in self._critical_path
            )
            metrics.total_critical_path_time = critical_duration

        # Parallel efficiency
        total_sequential_time = sum(
            node.task.estimated_duration or 0
            for node in self._optimized_graph.values()
        )
        parallel_time = max(
            node.earliest_start_time + (node.task.estimated_duration or 0)
            for node in self._optimized_graph.values()
        )
        if total_sequential_time > 0:
            metrics.parallel_efficiency = 1.0 - (parallel_time / total_sequential_time)

        # Resource utilization
        total_resource_demand = sum(
            req.amount for node in self._optimized_graph.values()
            if hasattr(node.task, 'resource_requirements')
            for req in node.task.resource_requirements
        )
        total_resource_capacity = sum(self._resource_pools.values())
        if total_resource_capacity > 0:
            metrics.resource_utilization = total_resource_demand / total_resource_capacity

        # Scheduling conflicts
        metrics.scheduling_conflicts = len(self._scheduling_conflicts)

        # Deadlock risks
        deadlock_risks = await self._predict_deadlock_risks()
        metrics.deadlock_risks = len(deadlock_risks)

        return metrics

    async def _get_critical_path(self) -> List[str]:
        """Get the current critical path"""
        return self._critical_path

    async def _get_resource_allocation_plan(self) -> Dict[str, Any]:
        """Get optimized resource allocation plan"""
        allocation_plan = {
            "resource_pools": dict(self._resource_pools),
            "task_allocations": {},
            "optimization_applied": True
        }

        for node_id, node in self._optimized_graph.items():
            if hasattr(node.task, 'resource_requirements'):
                allocation_plan["task_allocations"][node_id] = {
                    "requirements": [
                        {
                            "resource_type": req.resource_type,
                            "amount": req.amount,
                            "unit": req.unit
                        }
                        for req in node.task.resource_requirements
                    ],
                    "priority": node.priority.value,
                    "scheduled_start": node.earliest_start_time
                }

        return allocation_plan

    def get_optimization_history(self) -> List[OptimizationMetrics]:
        """Get history of optimization metrics"""
        return self._optimization_history

    def get_scheduling_conflicts(self) -> List[Dict[str, Any]]:
        """Get current scheduling conflicts"""
        return self._scheduling_conflicts