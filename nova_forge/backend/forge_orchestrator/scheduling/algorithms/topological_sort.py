"""
Topological sorting algorithm for task dependency resolution.

Implements Kahn's algorithm and DFS-based topological sorting with optimizations
for large task graphs and parallel execution planning.
"""

from typing import Dict, List, Set, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import asyncio
from collections import defaultdict, deque
import logging

from ..models import AgentTask, TaskDependency, DependencyType

logger = logging.getLogger(__name__)


class SortStrategy(Enum):
    """Topological sorting strategies."""
    KAHN = "kahn"  # Kahn's algorithm (BFS-based)
    DFS = "dfs"    # Depth-first search based
    PARALLEL_OPTIMIZED = "parallel_optimized"  # Optimized for parallel execution


@dataclass
class TopologicalResult:
    """Result of topological sorting operation."""
    sorted_tasks: List[str]
    execution_levels: List[List[str]]  # Tasks that can be executed in parallel
    has_cycles: bool
    cycles: List[List[str]] = field(default_factory=list)
    critical_paths: List[List[str]] = field(default_factory=list)
    max_parallelism: int = 0


@dataclass
class GraphMetrics:
    """Metrics about the task dependency graph."""
    total_tasks: int
    total_dependencies: int
    max_depth: int
    average_fanout: float
    bottleneck_tasks: List[str]  # Tasks with high dependency count


class TopologicalSorter:
    """
    Advanced topological sorting for task dependency graphs.

    Supports multiple sorting strategies and provides detailed analysis
    of task execution order and parallelization opportunities.
    """

    def __init__(self, strategy: SortStrategy = SortStrategy.PARALLEL_OPTIMIZED):
        self.strategy = strategy
        self.graph: Dict[str, Set[str]] = defaultdict(set)
        self.reverse_graph: Dict[str, Set[str]] = defaultdict(set)
        self.in_degree: Dict[str, int] = defaultdict(int)
        self.task_weights: Dict[str, float] = {}
        self.metrics: Optional[GraphMetrics] = None

    async def sort_tasks(self,
                        tasks: List[AgentTask],
                        dependencies: List[TaskDependency],
                        task_weights: Optional[Dict[str, float]] = None) -> TopologicalResult:
        """
        Sort tasks topologically based on dependencies.

        Args:
            tasks: List of tasks to sort
            dependencies: Task dependencies
            task_weights: Optional weights for prioritizing tasks

        Returns:
            TopologicalResult with sorted tasks and execution levels
        """
        try:
            # Build dependency graph
            await self._build_graph(tasks, dependencies, task_weights or {})

            # Calculate graph metrics
            self.metrics = await self._calculate_metrics()

            # Detect cycles first
            cycles = await self._detect_cycles()
            if cycles:
                logger.warning(f"Detected {len(cycles)} cycles in task graph")
                return TopologicalResult(
                    sorted_tasks=[],
                    execution_levels=[],
                    has_cycles=True,
                    cycles=cycles
                )

            # Perform topological sort based on strategy
            if self.strategy == SortStrategy.KAHN:
                result = await self._kahn_sort()
            elif self.strategy == SortStrategy.DFS:
                result = await self._dfs_sort()
            else:  # PARALLEL_OPTIMIZED
                result = await self._parallel_optimized_sort()

            # Calculate execution levels for parallel execution
            execution_levels = await self._calculate_execution_levels(result)

            # Find critical paths
            critical_paths = await self._find_critical_paths()

            return TopologicalResult(
                sorted_tasks=result,
                execution_levels=execution_levels,
                has_cycles=False,
                critical_paths=critical_paths,
                max_parallelism=max(len(level) for level in execution_levels) if execution_levels else 0
            )

        except Exception as e:
            logger.error(f"Error in topological sort: {e}")
            raise

    async def _build_graph(self,
                          tasks: List[AgentTask],
                          dependencies: List[TaskDependency],
                          weights: Dict[str, float]) -> None:
        """Build the dependency graph from tasks and dependencies."""
        # Initialize graph for all tasks
        task_ids = {task.id for task in tasks}
        for task_id in task_ids:
            self.graph[task_id] = set()
            self.reverse_graph[task_id] = set()
            self.in_degree[task_id] = 0

        self.task_weights = weights

        # Add dependencies
        for dep in dependencies:
            if dep.depends_on in task_ids and dep.task_id in task_ids:
                # depends_on -> task_id (task_id depends on depends_on)
                self.graph[dep.depends_on].add(dep.task_id)
                self.reverse_graph[dep.task_id].add(dep.depends_on)
                self.in_degree[dep.task_id] += 1

    async def _calculate_metrics(self) -> GraphMetrics:
        """Calculate metrics about the dependency graph."""
        total_tasks = len(self.graph)
        total_dependencies = sum(len(deps) for deps in self.graph.values())

        # Calculate max depth
        max_depth = 0
        for task_id in self.graph:
            if self.in_degree[task_id] == 0:  # Root task
                depth = await self._calculate_depth(task_id)
                max_depth = max(max_depth, depth)

        # Calculate average fanout
        avg_fanout = total_dependencies / total_tasks if total_tasks > 0 else 0

        # Find bottleneck tasks (high dependency count)
        bottlenecks = [
            task_id for task_id, deps in self.reverse_graph.items()
            if len(deps) > avg_fanout * 2
        ]

        return GraphMetrics(
            total_tasks=total_tasks,
            total_dependencies=total_dependencies,
            max_depth=max_depth,
            average_fanout=avg_fanout,
            bottleneck_tasks=bottlenecks
        )

    async def _calculate_depth(self, task_id: str, visited: Optional[Set[str]] = None) -> int:
        """Calculate the maximum depth from a task to any leaf."""
        if visited is None:
            visited = set()

        if task_id in visited:
            return 0

        visited.add(task_id)

        if not self.graph[task_id]:  # Leaf task
            return 1

        max_child_depth = 0
        for child in self.graph[task_id]:
            child_depth = await self._calculate_depth(child, visited.copy())
            max_child_depth = max(max_child_depth, child_depth)

        return max_child_depth + 1

    async def _detect_cycles(self) -> List[List[str]]:
        """Detect cycles in the dependency graph using DFS."""
        visited = set()
        rec_stack = set()
        cycles = []

        def dfs(task_id: str, path: List[str]) -> Optional[List[str]]:
            if task_id in rec_stack:
                # Found cycle
                cycle_start = path.index(task_id)
                return path[cycle_start:] + [task_id]

            if task_id in visited:
                return None

            visited.add(task_id)
            rec_stack.add(task_id)
            path.append(task_id)

            for neighbor in self.graph[task_id]:
                cycle = dfs(neighbor, path.copy())
                if cycle:
                    cycles.append(cycle)

            rec_stack.remove(task_id)
            return None

        for task_id in self.graph:
            if task_id not in visited:
                dfs(task_id, [])

        return cycles

    async def _kahn_sort(self) -> List[str]:
        """Kahn's algorithm for topological sorting."""
        result = []
        queue = deque()
        in_degree_copy = self.in_degree.copy()

        # Add all tasks with no dependencies to queue
        for task_id, degree in in_degree_copy.items():
            if degree == 0:
                queue.append(task_id)

        while queue:
            # Sort queue by weight if available
            if self.task_weights:
                queue = deque(sorted(queue, key=lambda x: self.task_weights.get(x, 0), reverse=True))

            current = queue.popleft()
            result.append(current)

            # Reduce in-degree for all dependent tasks
            for dependent in self.graph[current]:
                in_degree_copy[dependent] -= 1
                if in_degree_copy[dependent] == 0:
                    queue.append(dependent)

        return result

    async def _dfs_sort(self) -> List[str]:
        """DFS-based topological sorting."""
        visited = set()
        result = []

        def dfs(task_id: str):
            if task_id in visited:
                return

            visited.add(task_id)

            # Visit all dependencies first
            dependencies = sorted(self.graph[task_id],
                                key=lambda x: self.task_weights.get(x, 0),
                                reverse=True)

            for dep in dependencies:
                dfs(dep)

            result.append(task_id)

        # Start with tasks that have no dependencies
        root_tasks = [task_id for task_id, degree in self.in_degree.items() if degree == 0]
        root_tasks.sort(key=lambda x: self.task_weights.get(x, 0), reverse=True)

        for root in root_tasks:
            dfs(root)

        return result

    async def _parallel_optimized_sort(self) -> List[str]:
        """Optimized topological sort for maximum parallelization."""
        result = []
        in_degree_copy = self.in_degree.copy()

        while any(degree == 0 for degree in in_degree_copy.values()):
            # Find all tasks that can be executed in this level
            current_level = [
                task_id for task_id, degree in in_degree_copy.items()
                if degree == 0
            ]

            if not current_level:
                break

            # Sort by weight for consistent ordering
            current_level.sort(key=lambda x: self.task_weights.get(x, 0), reverse=True)

            # Process all tasks in current level
            for task_id in current_level:
                result.append(task_id)
                in_degree_copy[task_id] = -1  # Mark as processed

                # Update dependencies
                for dependent in self.graph[task_id]:
                    if in_degree_copy[dependent] > 0:
                        in_degree_copy[dependent] -= 1

        return result

    async def _calculate_execution_levels(self, sorted_tasks: List[str]) -> List[List[str]]:
        """Calculate execution levels for parallel processing."""
        levels = []
        processed = set()
        task_to_level = {}

        # Build levels based on dependencies
        for task_id in sorted_tasks:
            if task_id in processed:
                continue

            # Find the maximum level of all dependencies
            max_dep_level = -1
            for dep in self.reverse_graph[task_id]:
                if dep in task_to_level:
                    max_dep_level = max(max_dep_level, task_to_level[dep])

            # This task goes to the next level
            level = max_dep_level + 1

            # Ensure we have enough levels
            while len(levels) <= level:
                levels.append([])

            levels[level].append(task_id)
            task_to_level[task_id] = level
            processed.add(task_id)

        return levels

    async def _find_critical_paths(self) -> List[List[str]]:
        """Find critical paths in the task graph."""
        # Find all root tasks (no dependencies)
        roots = [task_id for task_id, degree in self.in_degree.items() if degree == 0]

        # Find all leaf tasks (no dependents)
        leaves = [task_id for task_id, deps in self.graph.items() if not deps]

        critical_paths = []

        for root in roots:
            for leaf in leaves:
                path = await self._find_longest_path(root, leaf)
                if path:
                    critical_paths.append(path)

        # Sort by path length (longest first)
        critical_paths.sort(key=len, reverse=True)

        return critical_paths[:5]  # Return top 5 critical paths

    async def _find_longest_path(self, start: str, end: str) -> Optional[List[str]]:
        """Find the longest path between two tasks."""
        if start == end:
            return [start]

        visited = set()

        def dfs(current: str, target: str, path: List[str]) -> Optional[List[str]]:
            if current == target:
                return path + [current]

            if current in visited:
                return None

            visited.add(current)
            longest_path = None

            for neighbor in self.graph[current]:
                result = dfs(neighbor, target, path + [current])
                if result and (not longest_path or len(result) > len(longest_path)):
                    longest_path = result

            visited.remove(current)
            return longest_path

        return dfs(start, end, [])