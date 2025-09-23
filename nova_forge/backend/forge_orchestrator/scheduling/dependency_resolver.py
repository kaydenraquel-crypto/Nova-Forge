"""
Nova Forge Task Dependency Resolver

Advanced dependency resolution system for intelligent task scheduling with automatic
dependency detection, deadlock prevention, and critical path optimization.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from collections import defaultdict, deque
import networkx as nx

from ..workflows.workflow_models import AgentTask, WorkflowDefinition, TaskType


logger = logging.getLogger(__name__)


class DependencyType(Enum):
    """Types of task dependencies"""
    COMPLETION = "completion"           # Task must complete before dependent can start
    DATA_DEPENDENCY = "data_dependency" # Dependent needs output from prerequisite
    RESOURCE_DEPENDENCY = "resource"    # Shared resource requirement
    TEMPORAL = "temporal"               # Time-based dependency
    CONDITIONAL = "conditional"         # Conditional dependency based on outcome
    SOFT_DEPENDENCY = "soft"           # Preference, not strict requirement


class DependencyStatus(Enum):
    """Status of dependency resolution"""
    PENDING = "pending"
    SATISFIED = "satisfied"
    BLOCKED = "blocked"
    FAILED = "failed"
    CIRCULAR = "circular"


@dataclass
class TaskDependency:
    """Represents a dependency between tasks"""
    dependent_task_id: str
    prerequisite_task_id: str
    dependency_type: DependencyType = DependencyType.COMPLETION
    condition: Optional[str] = None
    weight: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DependencyNode:
    """Node in the dependency graph"""
    task_id: str
    task: AgentTask
    prerequisites: Set[str] = field(default_factory=set)
    dependents: Set[str] = field(default_factory=set)
    status: DependencyStatus = DependencyStatus.PENDING
    resolved_at: Optional[datetime] = None
    critical_path_duration: float = 0.0
    priority_boost: float = 0.0


@dataclass
class DependencyResolutionResult:
    """Result of dependency resolution"""
    execution_order: List[str]
    dependency_graph: Dict[str, DependencyNode]
    critical_path: List[str]
    critical_path_duration: float
    parallel_groups: List[List[str]]
    blocked_tasks: List[str]
    circular_dependencies: List[List[str]]
    resolution_time_ms: float


class DependencyResolver:
    """
    Advanced dependency resolution engine for task scheduling.

    Features:
    - Automatic dependency detection and validation
    - Topological sorting with cycle detection
    - Critical path analysis for optimization
    - Parallel execution group identification
    - Resource-aware dependency management
    - Dynamic priority adjustment
    """

    def __init__(self):
        # Dependency tracking
        self._dependency_graph: Dict[str, DependencyNode] = {}
        self._dependency_edges: List[TaskDependency] = []
        self._resolved_tasks: Set[str] = set()

        # Analysis results
        self._critical_path: List[str] = []
        self._critical_path_duration: float = 0.0
        self._parallel_groups: List[List[str]] = []

        # Performance tracking
        self._resolution_history: List[DependencyResolutionResult] = []
        self._deadlock_count: int = 0

    async def resolve_dependencies(
        self,
        tasks: List[AgentTask],
        workflow_definition: Optional[WorkflowDefinition] = None
    ) -> DependencyResolutionResult:
        """Resolve task dependencies and create execution plan"""

        start_time = datetime.now(datetime.timezone.utc)

        try:
            # Initialize dependency graph
            await self._build_dependency_graph(tasks, workflow_definition)

            # Detect circular dependencies
            circular_deps = await self._detect_circular_dependencies()
            if circular_deps:
                logger.warning(f"Circular dependencies detected: {circular_deps}")

            # Perform topological sort
            execution_order = await self._topological_sort()

            # Analyze critical path
            await self._analyze_critical_path()

            # Identify parallel execution groups
            await self._identify_parallel_groups()

            # Find blocked tasks
            blocked_tasks = await self._find_blocked_tasks()

            # Calculate resolution time
            resolution_time = (datetime.now(datetime.timezone.utc) - start_time).total_seconds() * 1000

            result = DependencyResolutionResult(
                execution_order=execution_order,
                dependency_graph=self._dependency_graph.copy(),
                critical_path=self._critical_path.copy(),
                critical_path_duration=self._critical_path_duration,
                parallel_groups=self._parallel_groups.copy(),
                blocked_tasks=blocked_tasks,
                circular_dependencies=circular_deps,
                resolution_time_ms=resolution_time
            )

            # Store in history
            self._resolution_history.append(result)

            logger.info(f"Dependency resolution completed in {resolution_time:.2f}ms")
            return result

        except Exception as e:
            logger.error(f"Dependency resolution failed: {e}")
            raise

    async def _build_dependency_graph(
        self,
        tasks: List[AgentTask],
        workflow_definition: Optional[WorkflowDefinition]
    ) -> None:
        """Build the task dependency graph"""

        # Clear existing graph
        self._dependency_graph.clear()
        self._dependency_edges.clear()

        # Create nodes for all tasks
        for task in tasks:
            node = DependencyNode(
                task_id=task.id,
                task=task,
                prerequisites=set(task.dependencies) if task.dependencies else set()
            )
            self._dependency_graph[task.id] = node

        # Build dependency edges from task definitions
        for task in tasks:
            for dep_id in task.dependencies:
                if dep_id in self._dependency_graph:
                    # Add prerequisite relationship
                    dependency = TaskDependency(
                        dependent_task_id=task.id,
                        prerequisite_task_id=dep_id,
                        dependency_type=DependencyType.COMPLETION
                    )
                    self._dependency_edges.append(dependency)

                    # Update graph nodes
                    self._dependency_graph[dep_id].dependents.add(task.id)
                else:
                    logger.warning(f"Task {task.id} depends on non-existent task {dep_id}")

        # Add implicit dependencies based on task types and resources
        await self._add_implicit_dependencies(tasks)

        # Add workflow-level dependencies if provided
        if workflow_definition:
            await self._add_workflow_dependencies(workflow_definition)

        logger.info(f"Built dependency graph with {len(self._dependency_graph)} nodes and {len(self._dependency_edges)} edges")

    async def _add_implicit_dependencies(self, tasks: List[AgentTask]) -> None:
        """Add implicit dependencies based on task characteristics"""

        task_map = {task.id: task for task in tasks}

        # Group tasks by type for implicit ordering
        build_tasks = [t for t in tasks if t.task_type == TaskType.BUILD]
        test_tasks = [t for t in tasks if t.task_type == TaskType.TEST]
        deploy_tasks = [t for t in tasks if t.task_type == TaskType.DEPLOY]

        # Add implicit dependencies: BUILD -> TEST -> DEPLOY
        for test_task in test_tasks:
            for build_task in build_tasks:
                if not self._has_dependency(test_task.id, build_task.id):
                    # Test depends on build completion
                    self._add_dependency(
                        test_task.id,
                        build_task.id,
                        DependencyType.COMPLETION
                    )

        for deploy_task in deploy_tasks:
            for test_task in test_tasks:
                if not self._has_dependency(deploy_task.id, test_task.id):
                    # Deploy depends on test completion
                    self._add_dependency(
                        deploy_task.id,
                        test_task.id,
                        DependencyType.COMPLETION
                    )

        # Add resource-based dependencies for tasks requiring exclusive resources
        await self._add_resource_dependencies(tasks)

    async def _add_resource_dependencies(self, tasks: List[AgentTask]) -> None:
        """Add dependencies based on resource constraints"""

        # Group tasks by required resources
        resource_tasks = defaultdict(list)
        for task in tasks:
            for resource_req in task.resource_requirements:
                if resource_req.resource_type in ["exclusive_db", "exclusive_file"]:
                    resource_tasks[resource_req.resource_type].append(task)

        # Add mutual exclusion dependencies for exclusive resources
        for resource_type, resource_task_list in resource_tasks.items():
            if len(resource_task_list) > 1:
                # Sort by priority/creation order
                sorted_tasks = sorted(resource_task_list, key=lambda t: t.id)

                # Create sequential dependency chain
                for i in range(1, len(sorted_tasks)):
                    prev_task = sorted_tasks[i-1]
                    curr_task = sorted_tasks[i]

                    self._add_dependency(
                        curr_task.id,
                        prev_task.id,
                        DependencyType.RESOURCE_DEPENDENCY
                    )

    async def _add_workflow_dependencies(self, workflow_definition: WorkflowDefinition) -> None:
        """Add workflow-level dependencies"""

        # Add dependencies from condition groups
        for condition_group in workflow_definition.condition_groups:
            for branch in condition_group.branches:
                # Add dependencies between tasks in conditional branches
                for i in range(1, len(branch.tasks)):
                    prev_task = branch.tasks[i-1]
                    curr_task = branch.tasks[i]

                    self._add_dependency(
                        curr_task.id,
                        prev_task.id,
                        DependencyType.CONDITIONAL
                    )

    def _has_dependency(self, dependent_id: str, prerequisite_id: str) -> bool:
        """Check if dependency already exists"""
        return any(
            dep.dependent_task_id == dependent_id and dep.prerequisite_task_id == prerequisite_id
            for dep in self._dependency_edges
        )

    def _add_dependency(
        self,
        dependent_id: str,
        prerequisite_id: str,
        dep_type: DependencyType
    ) -> None:
        """Add a dependency edge"""

        dependency = TaskDependency(
            dependent_task_id=dependent_id,
            prerequisite_task_id=prerequisite_id,
            dependency_type=dep_type
        )

        self._dependency_edges.append(dependency)

        # Update graph nodes
        if dependent_id in self._dependency_graph:
            self._dependency_graph[dependent_id].prerequisites.add(prerequisite_id)

        if prerequisite_id in self._dependency_graph:
            self._dependency_graph[prerequisite_id].dependents.add(dependent_id)

    async def _detect_circular_dependencies(self) -> List[List[str]]:
        """Detect circular dependencies using DFS"""

        visited = set()
        rec_stack = set()
        cycles = []

        def dfs(node_id: str, path: List[str]) -> bool:
            if node_id in rec_stack:
                # Found cycle
                cycle_start = path.index(node_id)
                cycle = path[cycle_start:] + [node_id]
                cycles.append(cycle)
                return True

            if node_id in visited:
                return False

            visited.add(node_id)
            rec_stack.add(node_id)

            # Visit all dependents
            node = self._dependency_graph.get(node_id)
            if node:
                for dependent_id in node.dependents:
                    if dfs(dependent_id, path + [node_id]):
                        pass  # Continue finding all cycles

            rec_stack.remove(node_id)
            return False

        # Check all nodes for cycles
        for node_id in self._dependency_graph:
            if node_id not in visited:
                dfs(node_id, [])

        if cycles:
            self._deadlock_count += len(cycles)
            logger.warning(f"Detected {len(cycles)} circular dependencies")

        return cycles

    async def _topological_sort(self) -> List[str]:
        """Perform topological sort using Kahn's algorithm"""

        # Calculate in-degrees
        in_degree = {node_id: 0 for node_id in self._dependency_graph}
        for node in self._dependency_graph.values():
            for prerequisite_id in node.prerequisites:
                if prerequisite_id in in_degree:
                    in_degree[prerequisite_id] += 1

        # Find nodes with no incoming edges
        queue = deque([node_id for node_id, degree in in_degree.items() if degree == 0])
        execution_order = []

        while queue:
            current_id = queue.popleft()
            execution_order.append(current_id)

            # Update dependent nodes
            current_node = self._dependency_graph[current_id]
            for dependent_id in current_node.dependents:
                in_degree[dependent_id] -= 1
                if in_degree[dependent_id] == 0:
                    queue.append(dependent_id)

        # Check if all nodes were processed (no cycles)
        if len(execution_order) != len(self._dependency_graph):
            unprocessed = set(self._dependency_graph.keys()) - set(execution_order)
            logger.error(f"Topological sort incomplete. Unprocessed nodes: {unprocessed}")

        return execution_order

    async def _analyze_critical_path(self) -> None:
        """Analyze critical path for workflow optimization"""

        # Calculate longest path (critical path) using topological order
        topo_order = await self._topological_sort()

        # Initialize distances
        distances = {node_id: 0.0 for node_id in self._dependency_graph}
        predecessors = {node_id: None for node_id in self._dependency_graph}

        # Calculate longest paths
        for node_id in topo_order:
            node = self._dependency_graph[node_id]
            task_duration = node.task.estimated_duration_minutes or 30

            for dependent_id in node.dependents:
                new_distance = distances[node_id] + task_duration

                if new_distance > distances[dependent_id]:
                    distances[dependent_id] = new_distance
                    predecessors[dependent_id] = node_id

        # Find the node with maximum distance (end of critical path)
        max_distance = max(distances.values())
        critical_end = max(distances, key=distances.get)

        # Reconstruct critical path
        critical_path = []
        current = critical_end
        while current is not None:
            critical_path.append(current)
            current = predecessors[current]

        critical_path.reverse()

        # Update node critical path durations
        for node_id in self._dependency_graph:
            self._dependency_graph[node_id].critical_path_duration = distances[node_id]

        self._critical_path = critical_path
        self._critical_path_duration = max_distance

        logger.info(f"Critical path found with duration {max_distance:.1f} minutes: {' -> '.join(critical_path)}")

    async def _identify_parallel_groups(self) -> None:
        """Identify groups of tasks that can run in parallel"""

        execution_order = await self._topological_sort()
        parallel_groups = []

        # Group tasks by their dependency level
        levels = defaultdict(list)
        level_map = {}

        # Calculate levels using BFS
        queue = deque()
        for node_id in self._dependency_graph:
            if not self._dependency_graph[node_id].prerequisites:
                queue.append((node_id, 0))
                level_map[node_id] = 0

        while queue:
            node_id, level = queue.popleft()
            levels[level].append(node_id)

            # Process dependents
            for dependent_id in self._dependency_graph[node_id].dependents:
                if dependent_id not in level_map:
                    # Calculate level as max of all prerequisite levels + 1
                    dependent_node = self._dependency_graph[dependent_id]
                    max_prereq_level = max(
                        level_map.get(prereq_id, 0)
                        for prereq_id in dependent_node.prerequisites
                        if prereq_id in level_map
                    )
                    new_level = max_prereq_level + 1

                    if dependent_id not in level_map or new_level > level_map[dependent_id]:
                        level_map[dependent_id] = new_level
                        queue.append((dependent_id, new_level))

        # Convert levels to parallel groups
        for level in sorted(levels.keys()):
            if levels[level]:
                parallel_groups.append(levels[level])

        self._parallel_groups = parallel_groups

        logger.info(f"Identified {len(parallel_groups)} parallel execution levels")

    async def _find_blocked_tasks(self) -> List[str]:
        """Find tasks that are blocked by unsatisfied dependencies"""

        blocked_tasks = []

        for node_id, node in self._dependency_graph.items():
            if node.status == DependencyStatus.BLOCKED:
                blocked_tasks.append(node_id)
                continue

            # Check if all prerequisites are satisfied
            unsatisfied_prereqs = node.prerequisites - self._resolved_tasks

            if unsatisfied_prereqs:
                # Check if prerequisites exist
                missing_prereqs = []
                for prereq_id in unsatisfied_prereqs:
                    if prereq_id not in self._dependency_graph:
                        missing_prereqs.append(prereq_id)

                if missing_prereqs:
                    node.status = DependencyStatus.BLOCKED
                    blocked_tasks.append(node_id)
                    logger.warning(f"Task {node_id} blocked by missing prerequisites: {missing_prereqs}")

        return blocked_tasks

    async def mark_task_completed(self, task_id: str) -> None:
        """Mark a task as completed and update dependency status"""

        if task_id in self._dependency_graph:
            node = self._dependency_graph[task_id]
            node.status = DependencyStatus.SATISFIED
            node.resolved_at = datetime.now(datetime.timezone.utc)

            self._resolved_tasks.add(task_id)

            # Update dependent tasks
            for dependent_id in node.dependents:
                dependent_node = self._dependency_graph[dependent_id]

                # Check if all prerequisites are now satisfied
                unsatisfied = dependent_node.prerequisites - self._resolved_tasks
                if not unsatisfied:
                    dependent_node.status = DependencyStatus.SATISFIED

            logger.debug(f"Marked task {task_id} as completed")

    async def get_ready_tasks(self) -> List[str]:
        """Get list of tasks that are ready to execute"""

        ready_tasks = []

        for node_id, node in self._dependency_graph.items():
            if node.status == DependencyStatus.PENDING:
                # Check if all prerequisites are satisfied
                unsatisfied = node.prerequisites - self._resolved_tasks
                if not unsatisfied:
                    ready_tasks.append(node_id)

        return ready_tasks

    async def calculate_priority_adjustments(self) -> Dict[str, float]:
        """Calculate priority adjustments based on critical path analysis"""

        priority_adjustments = {}

        for node_id, node in self._dependency_graph.items():
            base_priority = 1.0

            # Boost priority for critical path tasks
            if node_id in self._critical_path:
                base_priority += 2.0

            # Boost priority based on number of dependents
            dependent_boost = len(node.dependents) * 0.1
            base_priority += dependent_boost

            # Boost priority based on critical path duration
            duration_boost = node.critical_path_duration / 100.0  # Normalize
            base_priority += duration_boost

            priority_adjustments[node_id] = base_priority
            node.priority_boost = base_priority

        return priority_adjustments

    def get_dependency_statistics(self) -> Dict[str, Any]:
        """Get dependency resolution statistics"""

        total_tasks = len(self._dependency_graph)
        resolved_tasks = len(self._resolved_tasks)
        blocked_tasks = len([n for n in self._dependency_graph.values() if n.status == DependencyStatus.BLOCKED])

        return {
            "total_tasks": total_tasks,
            "resolved_tasks": resolved_tasks,
            "blocked_tasks": blocked_tasks,
            "completion_percentage": (resolved_tasks / total_tasks * 100) if total_tasks > 0 else 0,
            "critical_path_length": len(self._critical_path),
            "critical_path_duration": self._critical_path_duration,
            "parallel_groups": len(self._parallel_groups),
            "dependency_edges": len(self._dependency_edges),
            "deadlock_incidents": self._deadlock_count,
            "resolution_history": len(self._resolution_history)
        }

    def export_dependency_graph(self) -> Dict[str, Any]:
        """Export dependency graph for visualization"""

        nodes = []
        edges = []

        # Export nodes
        for node_id, node in self._dependency_graph.items():
            nodes.append({
                "id": node_id,
                "label": node.task.name,
                "task_type": node.task.task_type.value,
                "status": node.status.value,
                "critical_path_duration": node.critical_path_duration,
                "priority_boost": node.priority_boost,
                "is_critical": node_id in self._critical_path
            })

        # Export edges
        for dependency in self._dependency_edges:
            edges.append({
                "from": dependency.prerequisite_task_id,
                "to": dependency.dependent_task_id,
                "type": dependency.dependency_type.value,
                "weight": dependency.weight
            })

        return {
            "nodes": nodes,
            "edges": edges,
            "critical_path": self._critical_path,
            "parallel_groups": self._parallel_groups
        }