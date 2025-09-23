"""
Critical Path Method (CPM) analysis for workflow optimization.

Implements critical path analysis to identify the longest sequence of dependent tasks
and optimize workflow execution times with resource constraints.
"""

from typing import Dict, List, Set, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import asyncio
from datetime import datetime, timedelta
import logging
from collections import defaultdict

from ..models import AgentTask, TaskDependency, ResourceRequirement

logger = logging.getLogger(__name__)


@dataclass
class TaskTimeEstimate:
    """Time estimates for a task."""
    optimistic: timedelta  # Best case scenario
    most_likely: timedelta  # Most probable duration
    pessimistic: timedelta  # Worst case scenario
    expected: timedelta = field(init=False)  # PERT calculation

    def __post_init__(self):
        # PERT formula: (O + 4M + P) / 6
        total_seconds = (
            self.optimistic.total_seconds() +
            4 * self.most_likely.total_seconds() +
            self.pessimistic.total_seconds()
        ) / 6
        self.expected = timedelta(seconds=total_seconds)


@dataclass
class CriticalPathNode:
    """Node in the critical path analysis."""
    task_id: str
    duration: timedelta
    earliest_start: timedelta = timedelta(0)
    earliest_finish: timedelta = timedelta(0)
    latest_start: timedelta = timedelta(0)
    latest_finish: timedelta = timedelta(0)
    total_float: timedelta = timedelta(0)
    free_float: timedelta = timedelta(0)
    is_critical: bool = False
    predecessors: List[str] = field(default_factory=list)
    successors: List[str] = field(default_factory=list)


@dataclass
class CriticalPathResult:
    """Result of critical path analysis."""
    critical_paths: List[List[str]]
    project_duration: timedelta
    nodes: Dict[str, CriticalPathNode]
    slack_analysis: Dict[str, timedelta]
    bottlenecks: List[str]
    optimization_opportunities: List[Dict[str, Any]]
    risk_assessment: Dict[str, float]  # Risk scores for tasks


@dataclass
class ResourceConstraint:
    """Resource constraint affecting task scheduling."""
    resource_type: str
    max_capacity: int
    current_usage: int = 0
    tasks_using: List[str] = field(default_factory=list)


class CriticalPathAnalyzer:
    """
    Advanced Critical Path Method analyzer for workflow optimization.

    Provides comprehensive analysis including:
    - Critical path identification
    - Float/slack calculations
    - Resource constraint analysis
    - Risk assessment
    - Optimization recommendations
    """

    def __init__(self):
        self.nodes: Dict[str, CriticalPathNode] = {}
        self.resource_constraints: Dict[str, ResourceConstraint] = {}
        self.variance_threshold: float = 0.1  # 10% variance threshold

    async def analyze_critical_path(self,
                                   tasks: List[AgentTask],
                                   dependencies: List[TaskDependency],
                                   time_estimates: Dict[str, TaskTimeEstimate],
                                   resource_constraints: Optional[List[ResourceConstraint]] = None) -> CriticalPathResult:
        """
        Perform comprehensive critical path analysis.

        Args:
            tasks: List of tasks in the workflow
            dependencies: Task dependencies
            time_estimates: Duration estimates for each task
            resource_constraints: Optional resource constraints

        Returns:
            CriticalPathResult with analysis findings
        """
        try:
            # Initialize analysis
            await self._initialize_nodes(tasks, dependencies, time_estimates)

            if resource_constraints:
                self.resource_constraints = {rc.resource_type: rc for rc in resource_constraints}

            # Perform forward pass (calculate earliest times)
            await self._forward_pass()

            # Perform backward pass (calculate latest times)
            await self._backward_pass()

            # Calculate float values
            await self._calculate_float()

            # Identify critical paths
            critical_paths = await self._identify_critical_paths()

            # Analyze resource constraints
            bottlenecks = await self._analyze_bottlenecks()

            # Generate optimization opportunities
            optimization_ops = await self._identify_optimization_opportunities()

            # Assess risks
            risk_assessment = await self._assess_risks(time_estimates)

            # Calculate slack analysis
            slack_analysis = {
                node_id: node.total_float
                for node_id, node in self.nodes.items()
            }

            project_duration = max(node.earliest_finish for node in self.nodes.values())

            return CriticalPathResult(
                critical_paths=critical_paths,
                project_duration=project_duration,
                nodes=self.nodes.copy(),
                slack_analysis=slack_analysis,
                bottlenecks=bottlenecks,
                optimization_opportunities=optimization_ops,
                risk_assessment=risk_assessment
            )

        except Exception as e:
            logger.error(f"Error in critical path analysis: {e}")
            raise

    async def _initialize_nodes(self,
                               tasks: List[AgentTask],
                               dependencies: List[TaskDependency],
                               time_estimates: Dict[str, TaskTimeEstimate]) -> None:
        """Initialize nodes for critical path analysis."""
        # Create nodes for all tasks
        for task in tasks:
            duration = time_estimates.get(task.id, TaskTimeEstimate(
                optimistic=timedelta(hours=1),
                most_likely=timedelta(hours=2),
                pessimistic=timedelta(hours=4)
            )).expected

            self.nodes[task.id] = CriticalPathNode(
                task_id=task.id,
                duration=duration
            )

        # Build predecessor and successor relationships
        for dep in dependencies:
            if dep.task_id in self.nodes and dep.depends_on in self.nodes:
                self.nodes[dep.task_id].predecessors.append(dep.depends_on)
                self.nodes[dep.depends_on].successors.append(dep.task_id)

    async def _forward_pass(self) -> None:
        """Calculate earliest start and finish times."""
        # Topological sort for processing order
        processed = set()
        to_process = [node_id for node_id, node in self.nodes.items() if not node.predecessors]

        while to_process:
            current_id = to_process.pop(0)
            if current_id in processed:
                continue

            current_node = self.nodes[current_id]

            # Calculate earliest start
            if current_node.predecessors:
                max_predecessor_finish = max(
                    self.nodes[pred_id].earliest_finish
                    for pred_id in current_node.predecessors
                    if pred_id in processed
                )
                current_node.earliest_start = max_predecessor_finish
            else:
                current_node.earliest_start = timedelta(0)

            # Calculate earliest finish
            current_node.earliest_finish = current_node.earliest_start + current_node.duration

            processed.add(current_id)

            # Add successors to processing queue
            for successor_id in current_node.successors:
                successor = self.nodes[successor_id]
                if all(pred_id in processed for pred_id in successor.predecessors):
                    to_process.append(successor_id)

    async def _backward_pass(self) -> None:
        """Calculate latest start and finish times."""
        # Find project end time
        project_end = max(node.earliest_finish for node in self.nodes.values())

        # Initialize end nodes
        processed = set()
        to_process = [
            node_id for node_id, node in self.nodes.items()
            if not node.successors
        ]

        for node_id in to_process:
            self.nodes[node_id].latest_finish = project_end

        while to_process:
            current_id = to_process.pop(0)
            if current_id in processed:
                continue

            current_node = self.nodes[current_id]

            # Calculate latest finish (if not already set)
            if current_node.successors and current_id not in [n for n, node in self.nodes.items() if not node.successors]:
                min_successor_start = min(
                    self.nodes[succ_id].latest_start
                    for succ_id in current_node.successors
                    if succ_id in processed
                )
                current_node.latest_finish = min_successor_start

            # Calculate latest start
            current_node.latest_start = current_node.latest_finish - current_node.duration

            processed.add(current_id)

            # Add predecessors to processing queue
            for predecessor_id in current_node.predecessors:
                predecessor = self.nodes[predecessor_id]
                if all(succ_id in processed for succ_id in predecessor.successors):
                    to_process.append(predecessor_id)

    async def _calculate_float(self) -> None:
        """Calculate total float and free float for all tasks."""
        for node_id, node in self.nodes.items():
            # Total Float = Latest Start - Earliest Start
            node.total_float = node.latest_start - node.earliest_start

            # Free Float = minimum(Earliest Start of Successors) - Earliest Finish
            if node.successors:
                min_successor_earliest_start = min(
                    self.nodes[succ_id].earliest_start
                    for succ_id in node.successors
                )
                node.free_float = min_successor_earliest_start - node.earliest_finish
            else:
                node.free_float = node.total_float

            # Mark critical tasks (zero float)
            node.is_critical = node.total_float <= timedelta(seconds=1)  # Allow for rounding errors

    async def _identify_critical_paths(self) -> List[List[str]]:
        """Identify all critical paths in the network."""
        critical_paths = []

        # Find critical start nodes (no predecessors and critical)
        critical_starts = [
            node_id for node_id, node in self.nodes.items()
            if node.is_critical and not node.predecessors
        ]

        # Trace each critical path
        for start_id in critical_starts:
            paths = await self._trace_critical_path(start_id, [])
            critical_paths.extend(paths)

        # Remove duplicate paths
        unique_paths = []
        for path in critical_paths:
            if path not in unique_paths:
                unique_paths.append(path)

        return unique_paths

    async def _trace_critical_path(self, current_id: str, current_path: List[str]) -> List[List[str]]:
        """Recursively trace critical paths from a given node."""
        current_path = current_path + [current_id]
        current_node = self.nodes[current_id]

        # Find critical successors
        critical_successors = [
            succ_id for succ_id in current_node.successors
            if self.nodes[succ_id].is_critical
        ]

        if not critical_successors:
            # End of critical path
            return [current_path]

        # Continue tracing through all critical successors
        all_paths = []
        for successor_id in critical_successors:
            paths = await self._trace_critical_path(successor_id, current_path)
            all_paths.extend(paths)

        return all_paths

    async def _analyze_bottlenecks(self) -> List[str]:
        """Identify resource and schedule bottlenecks."""
        bottlenecks = []

        # Critical path bottlenecks
        critical_tasks = [
            node_id for node_id, node in self.nodes.items()
            if node.is_critical
        ]

        # Resource bottlenecks
        resource_bottlenecks = []
        for resource_type, constraint in self.resource_constraints.items():
            if constraint.current_usage >= constraint.max_capacity * 0.9:  # 90% utilization threshold
                resource_bottlenecks.extend(constraint.tasks_using)

        # High dependency tasks
        dependency_bottlenecks = [
            node_id for node_id, node in self.nodes.items()
            if len(node.successors) > 3  # Tasks with many dependents
        ]

        bottlenecks.extend(critical_tasks)
        bottlenecks.extend(resource_bottlenecks)
        bottlenecks.extend(dependency_bottlenecks)

        return list(set(bottlenecks))  # Remove duplicates

    async def _identify_optimization_opportunities(self) -> List[Dict[str, Any]]:
        """Identify opportunities to optimize the workflow."""
        opportunities = []

        # Tasks with high float that could be delayed
        high_float_tasks = [
            (node_id, node.total_float)
            for node_id, node in self.nodes.items()
            if node.total_float > timedelta(hours=4)  # More than 4 hours of slack
        ]

        if high_float_tasks:
            opportunities.append({
                'type': 'resource_reallocation',
                'description': 'Tasks with high slack could have resources reallocated',
                'tasks': [task_id for task_id, _ in high_float_tasks],
                'potential_savings': max(float_time.total_seconds() for _, float_time in high_float_tasks) / 3600
            })

        # Parallel execution opportunities
        parallel_opportunities = await self._find_parallel_opportunities()
        if parallel_opportunities:
            opportunities.append({
                'type': 'parallelization',
                'description': 'Tasks that could be executed in parallel',
                'task_groups': parallel_opportunities,
                'potential_time_savings': '20-40%'
            })

        # Critical path shortening opportunities
        critical_tasks = [node_id for node_id, node in self.nodes.items() if node.is_critical]
        if len(critical_tasks) > 1:
            opportunities.append({
                'type': 'critical_path_reduction',
                'description': 'Consider fast-tracking or crashing critical path activities',
                'critical_tasks': critical_tasks,
                'recommendation': 'Focus additional resources on critical path tasks'
            })

        return opportunities

    async def _find_parallel_opportunities(self) -> List[List[str]]:
        """Find tasks that could be executed in parallel."""
        parallel_groups = []

        # Group tasks by their earliest start time
        start_time_groups = defaultdict(list)
        for node_id, node in self.nodes.items():
            if not node.is_critical:  # Focus on non-critical tasks
                start_time_groups[node.earliest_start].append(node_id)

        # Find groups with multiple tasks
        for start_time, tasks in start_time_groups.items():
            if len(tasks) > 1:
                # Check if tasks are truly independent
                independent_tasks = []
                for task_id in tasks:
                    task_deps = set(self.nodes[task_id].predecessors)
                    other_tasks = set(tasks) - {task_id}

                    if not task_deps.intersection(other_tasks):
                        independent_tasks.append(task_id)

                if len(independent_tasks) > 1:
                    parallel_groups.append(independent_tasks)

        return parallel_groups

    async def _assess_risks(self, time_estimates: Dict[str, TaskTimeEstimate]) -> Dict[str, float]:
        """Assess risk levels for tasks based on time variance."""
        risk_scores = {}

        for task_id, estimate in time_estimates.items():
            if task_id not in self.nodes:
                continue

            # Calculate coefficient of variation
            variance_seconds = (
                (estimate.pessimistic.total_seconds() - estimate.optimistic.total_seconds()) ** 2
            ) / 36  # PERT variance formula

            std_dev = variance_seconds ** 0.5
            mean = estimate.expected.total_seconds()

            coefficient_of_variation = std_dev / mean if mean > 0 else 0

            # Risk score based on variance and criticality
            base_risk = min(coefficient_of_variation * 10, 1.0)  # Normalize to 0-1

            # Increase risk for critical tasks
            if self.nodes[task_id].is_critical:
                base_risk *= 1.5

            # Increase risk for bottleneck tasks
            if len(self.nodes[task_id].successors) > 2:
                base_risk *= 1.2

            risk_scores[task_id] = min(base_risk, 1.0)

        return risk_scores

    def get_schedule_recommendations(self, result: CriticalPathResult) -> List[Dict[str, Any]]:
        """Generate specific scheduling recommendations."""
        recommendations = []

        # Critical path recommendations
        if result.critical_paths:
            recommendations.append({
                'priority': 'HIGH',
                'type': 'critical_path_management',
                'title': 'Monitor Critical Path Tasks',
                'description': f'Focus on {len(result.critical_paths[0])} critical path tasks',
                'action_items': [
                    'Allocate best resources to critical tasks',
                    'Implement daily progress monitoring',
                    'Prepare contingency plans for high-risk critical tasks'
                ]
            })

        # High-risk task recommendations
        high_risk_tasks = [
            task_id for task_id, risk in result.risk_assessment.items()
            if risk > 0.7
        ]

        if high_risk_tasks:
            recommendations.append({
                'priority': 'MEDIUM',
                'type': 'risk_mitigation',
                'title': 'Mitigate High-Risk Tasks',
                'description': f'Address {len(high_risk_tasks)} high-risk tasks',
                'tasks': high_risk_tasks,
                'action_items': [
                    'Add buffer time to high-risk tasks',
                    'Identify alternative approaches',
                    'Prepare backup resources'
                ]
            })

        # Resource optimization recommendations
        if result.optimization_opportunities:
            recommendations.append({
                'priority': 'LOW',
                'type': 'optimization',
                'title': 'Optimize Resource Allocation',
                'description': 'Implement identified optimization opportunities',
                'opportunities': result.optimization_opportunities
            })

        return recommendations