"""
Test suite for the dependency resolution system.

Validates the entire scheduling and dependency system including:
- Dependency resolution
- Deadlock detection
- Resource allocation
- Task scheduling
- Critical path analysis
- Load balancing
"""

import asyncio
import unittest
from datetime import datetime, timedelta
from typing import List, Dict
import sys
import os

# Add the parent directory to the path to import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dependency_resolver import DependencyResolver, DependencyResolutionResult
from deadlock_detector import DeadlockDetector, DeadlockIncident
from resource_allocator import ResourceAllocator, ResourceAllocation, AllocationStrategy
from task_scheduler import IntelligentTaskScheduler
from algorithms.topological_sort import TopologicalSorter, TopologicalResult, SortStrategy
from algorithms.critical_path import CriticalPathAnalyzer, TaskTimeEstimate, CriticalPathResult
from algorithms.load_balancer import LoadBalancer, LoadBalancingStrategy, AgentMetrics, LoadBalancingResult

from models import (
    AgentTask, TaskDependency, TaskPriority, TaskStatus, DependencyType,
    AgentCapability, ResourceRequirement, WorkflowDefinition
)


class TestDependencyResolutionSystem(unittest.TestCase):
    """Comprehensive test suite for the dependency resolution system."""

    def setUp(self):
        """Set up test fixtures."""
        self.dependency_resolver = DependencyResolver()
        self.deadlock_detector = DeadlockDetector()
        self.resource_allocator = ResourceAllocator()
        self.task_scheduler = IntelligentTaskScheduler()
        self.topological_sorter = TopologicalSorter()
        self.critical_path_analyzer = CriticalPathAnalyzer()
        self.load_balancer = LoadBalancer()

        # Create test tasks
        self.test_tasks = self._create_test_tasks()
        self.test_dependencies = self._create_test_dependencies()
        self.test_agents = self._create_test_agents()

    def _create_test_tasks(self) -> List[AgentTask]:
        """Create a set of test tasks with various characteristics."""
        tasks = []

        # Task A: Entry point task
        tasks.append(AgentTask(
            id="task_a",
            name="Initialize System",
            description="Initialize the system components",
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
            required_capabilities=["system_init"],
            resource_requirements={"cpu": 2, "memory": 1024},
            estimated_duration=timedelta(minutes=30),
            created_at=datetime.now()
        ))

        # Task B: Depends on A
        tasks.append(AgentTask(
            id="task_b",
            name="Load Configuration",
            description="Load system configuration",
            priority=TaskPriority.MEDIUM,
            status=TaskStatus.PENDING,
            required_capabilities=["config_management"],
            resource_requirements={"cpu": 1, "memory": 512},
            estimated_duration=timedelta(minutes=15),
            created_at=datetime.now()
        ))

        # Task C: Depends on A
        tasks.append(AgentTask(
            id="task_c",
            name="Initialize Database",
            description="Initialize database connections",
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
            required_capabilities=["database"],
            resource_requirements={"cpu": 1, "memory": 2048, "storage": 100},
            estimated_duration=timedelta(minutes=20),
            created_at=datetime.now()
        ))

        # Task D: Depends on B and C
        tasks.append(AgentTask(
            id="task_d",
            name="Start Services",
            description="Start application services",
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
            required_capabilities=["service_management"],
            resource_requirements={"cpu": 3, "memory": 4096},
            estimated_duration=timedelta(minutes=45),
            created_at=datetime.now()
        ))

        # Task E: Independent task
        tasks.append(AgentTask(
            id="task_e",
            name="Generate Reports",
            description="Generate system reports",
            priority=TaskPriority.LOW,
            status=TaskStatus.PENDING,
            required_capabilities=["reporting"],
            resource_requirements={"cpu": 1, "memory": 1024},
            estimated_duration=timedelta(hours=1),
            created_at=datetime.now()
        ))

        return tasks

    def _create_test_dependencies(self) -> List[TaskDependency]:
        """Create test dependencies between tasks."""
        return [
            TaskDependency(
                task_id="task_b",
                depends_on="task_a",
                dependency_type=DependencyType.HARD
            ),
            TaskDependency(
                task_id="task_c",
                depends_on="task_a",
                dependency_type=DependencyType.HARD
            ),
            TaskDependency(
                task_id="task_d",
                depends_on="task_b",
                dependency_type=DependencyType.HARD
            ),
            TaskDependency(
                task_id="task_d",
                depends_on="task_c",
                dependency_type=DependencyType.HARD
            )
        ]

    def _create_test_agents(self) -> Dict[str, AgentMetrics]:
        """Create test agents with metrics."""
        return {
            "agent_1": AgentMetrics(
                agent_id="agent_1",
                current_load=0.3,
                active_tasks=2,
                average_response_time=timedelta(seconds=5),
                success_rate=0.95,
                capabilities=[
                    AgentCapability(name="system_init", proficiency=0.9),
                    AgentCapability(name="config_management", proficiency=0.8)
                ],
                resource_capacity={"cpu": 4, "memory": 8192, "storage": 1000},
                resource_usage={"cpu": 1, "memory": 2048, "storage": 100},
                last_updated=datetime.now()
            ),
            "agent_2": AgentMetrics(
                agent_id="agent_2",
                current_load=0.5,
                active_tasks=3,
                average_response_time=timedelta(seconds=3),
                success_rate=0.92,
                capabilities=[
                    AgentCapability(name="database", proficiency=0.95),
                    AgentCapability(name="service_management", proficiency=0.85)
                ],
                resource_capacity={"cpu": 8, "memory": 16384, "storage": 2000},
                resource_usage={"cpu": 4, "memory": 8192, "storage": 500},
                last_updated=datetime.now()
            ),
            "agent_3": AgentMetrics(
                agent_id="agent_3",
                current_load=0.2,
                active_tasks=1,
                average_response_time=timedelta(seconds=8),
                success_rate=0.88,
                capabilities=[
                    AgentCapability(name="reporting", proficiency=0.9),
                    AgentCapability(name="config_management", proficiency=0.7)
                ],
                resource_capacity={"cpu": 2, "memory": 4096, "storage": 500},
                resource_usage={"cpu": 0, "memory": 1024, "storage": 50},
                last_updated=datetime.now()
            )
        }

    async def test_dependency_resolution(self):
        """Test basic dependency resolution."""
        print("Testing dependency resolution...")

        result = await self.dependency_resolver.resolve_dependencies(
            self.test_tasks,
            self.test_dependencies
        )

        self.assertIsInstance(result, DependencyResolutionResult)
        self.assertFalse(result.has_circular_dependencies)
        self.assertTrue(len(result.execution_order) == len(self.test_tasks))

        # Verify execution order respects dependencies
        order_map = {task_id: index for index, task_id in enumerate(result.execution_order)}

        # Task A should come before B and C
        self.assertLess(order_map["task_a"], order_map["task_b"])
        self.assertLess(order_map["task_a"], order_map["task_c"])

        # Task B and C should come before D
        self.assertLess(order_map["task_b"], order_map["task_d"])
        self.assertLess(order_map["task_c"], order_map["task_d"])

        print("✓ Dependency resolution test passed")

    async def test_circular_dependency_detection(self):
        """Test circular dependency detection."""
        print("Testing circular dependency detection...")

        # Create circular dependencies
        circular_deps = self.test_dependencies + [
            TaskDependency(
                task_id="task_a",
                depends_on="task_d",
                dependency_type=DependencyType.HARD
            )
        ]

        result = await self.dependency_resolver.resolve_dependencies(
            self.test_tasks,
            circular_deps
        )

        self.assertTrue(result.has_circular_dependencies)
        self.assertTrue(len(result.circular_dependencies) > 0)

        print("✓ Circular dependency detection test passed")

    async def test_deadlock_detection(self):
        """Test deadlock detection system."""
        print("Testing deadlock detection...")

        # Set up tasks in deadlock detector
        for task in self.test_tasks:
            await self.deadlock_detector.register_task(task)

        for dep in self.test_dependencies:
            await self.deadlock_detector.add_dependency(dep.task_id, dep.depends_on)

        # Check for deadlocks
        deadlocks = await self.deadlock_detector.detect_deadlocks()
        self.assertIsInstance(deadlocks, list)

        # With normal dependencies, should be no deadlocks
        self.assertEqual(len(deadlocks), 0)

        print("✓ Deadlock detection test passed")

    async def test_resource_allocation(self):
        """Test resource allocation system."""
        print("Testing resource allocation...")

        for task in self.test_tasks:
            allocation = await self.resource_allocator.allocate_resources(
                task,
                priority=float(task.priority.value),
                strategy=AllocationStrategy.BALANCED
            )

            self.assertIsInstance(allocation, dict)

            # Check that allocation respects resource requirements
            if hasattr(task, 'resource_requirements'):
                for resource, amount in task.resource_requirements.items():
                    if resource in allocation:
                        self.assertGreaterEqual(allocation[resource].allocated_amount, amount)

        print("✓ Resource allocation test passed")

    async def test_topological_sorting(self):
        """Test topological sorting algorithms."""
        print("Testing topological sorting...")

        # Test different sorting strategies
        strategies = [SortStrategy.KAHN, SortStrategy.DFS, SortStrategy.PARALLEL_OPTIMIZED]

        for strategy in strategies:
            sorter = TopologicalSorter(strategy)
            result = await sorter.sort_tasks(self.test_tasks, self.test_dependencies)

            self.assertIsInstance(result, TopologicalResult)
            self.assertFalse(result.has_cycles)
            self.assertTrue(len(result.sorted_tasks) == len(self.test_tasks))
            self.assertTrue(len(result.execution_levels) > 0)

        print("✓ Topological sorting test passed")

    async def test_critical_path_analysis(self):
        """Test critical path analysis."""
        print("Testing critical path analysis...")

        # Create time estimates
        time_estimates = {}
        for task in self.test_tasks:
            time_estimates[task.id] = TaskTimeEstimate(
                optimistic=task.estimated_duration * 0.8,
                most_likely=task.estimated_duration,
                pessimistic=task.estimated_duration * 1.5
            )

        result = await self.critical_path_analyzer.analyze_critical_path(
            self.test_tasks,
            self.test_dependencies,
            time_estimates
        )

        self.assertIsInstance(result, CriticalPathResult)
        self.assertTrue(len(result.critical_paths) > 0)
        self.assertIsInstance(result.project_duration, timedelta)
        self.assertTrue(len(result.nodes) == len(self.test_tasks))

        print("✓ Critical path analysis test passed")

    async def test_load_balancing(self):
        """Test load balancing algorithms."""
        print("Testing load balancing...")

        agent_metrics = self._create_test_agents()
        available_agents = list(agent_metrics.keys())

        # Test different load balancing strategies
        strategies = [
            LoadBalancingStrategy.ROUND_ROBIN,
            LoadBalancingStrategy.LEAST_CONNECTIONS,
            LoadBalancingStrategy.RESOURCE_AWARE,
            LoadBalancingStrategy.CAPABILITY_BASED,
            LoadBalancingStrategy.ADAPTIVE
        ]

        for strategy in strategies:
            balancer = LoadBalancer(strategy)
            result = await balancer.assign_tasks(
                self.test_tasks,
                available_agents,
                agent_metrics
            )

            self.assertIsInstance(result, LoadBalancingResult)
            self.assertEqual(len(result.assignments), len(self.test_tasks))

            # Verify all tasks are assigned
            for task in self.test_tasks:
                self.assertIn(task.id, result.assignments)
                self.assertIn(result.assignments[task.id], available_agents)

        print("✓ Load balancing test passed")

    async def test_integrated_scheduling(self):
        """Test the integrated task scheduling system."""
        print("Testing integrated scheduling...")

        # Create a workflow definition
        workflow_def = WorkflowDefinition(
            id="test_workflow",
            name="Test Workflow",
            description="Test workflow for dependency resolution",
            tasks=self.test_tasks,
            dependencies=self.test_dependencies,
            created_at=datetime.now()
        )

        # Schedule the workflow
        result = await self.task_scheduler.schedule_workflow(
            workflow_def,
            list(self._create_test_agents().keys())
        )

        self.assertIsNotNone(result)
        self.assertTrue(hasattr(result, 'scheduled_tasks'))

        print("✓ Integrated scheduling test passed")

    async def test_performance_metrics(self):
        """Test performance metrics and monitoring."""
        print("Testing performance metrics...")

        # Test dependency resolver metrics
        result = await self.dependency_resolver.resolve_dependencies(
            self.test_tasks,
            self.test_dependencies
        )

        self.assertIsNotNone(result.resolution_time)
        self.assertIsNotNone(result.complexity_metrics)

        # Test load balancer performance insights
        agent_metrics = self._create_test_agents()
        balancer = LoadBalancer()

        # Perform some assignments first
        await balancer.assign_tasks(
            self.test_tasks,
            list(agent_metrics.keys()),
            agent_metrics
        )

        insights = balancer.get_performance_insights()
        self.assertIsInstance(insights, dict)
        self.assertIn("total_assignments", insights)

        print("✓ Performance metrics test passed")

    async def run_all_tests(self):
        """Run all tests in sequence."""
        print("Starting comprehensive dependency resolution system tests...\n")

        try:
            await self.test_dependency_resolution()
            await self.test_circular_dependency_detection()
            await self.test_deadlock_detection()
            await self.test_resource_allocation()
            await self.test_topological_sorting()
            await self.test_critical_path_analysis()
            await self.test_load_balancing()
            await self.test_integrated_scheduling()
            await self.test_performance_metrics()

            print("\n" + "="*50)
            print("✅ ALL TESTS PASSED SUCCESSFULLY!")
            print("="*50)

        except Exception as e:
            print(f"\n❌ TEST FAILED: {e}")
            raise


async def main():
    """Main test runner."""
    test_suite = TestDependencyResolutionSystem()
    test_suite.setUp()
    await test_suite.run_all_tests()


if __name__ == "__main__":
    # Run the test suite
    asyncio.run(main())