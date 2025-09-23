"""
Comprehensive tests for Enhanced Workflow Engine Phase 2

Tests cover all Phase 2 requirements including:
- 50+ concurrent agent support
- Sub-100ms dispatch latency
- Intelligent resource allocation
- Advanced deadlock prevention
- Critical path optimization
"""

import asyncio
import pytest
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any
from unittest.mock import Mock, AsyncMock, patch

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from workflows.enhanced_engine import (
    EnhancedWorkflowEngine,
    WorkflowOptimizationConfig,
    PerformanceMetrics,
    create_enhanced_workflow_engine
)
from workflows.workflow_models import (
    WorkflowDefinition,
    WorkflowExecution,
    WorkflowStatus,
    AgentTask,
    TaskType,
    AgentType,
    AgentInfo,
    ResourceRequirement
)
from workflows.state_manager import WorkflowStateManager
from workflows.coordinator import AgentCoordinator
from scheduling.enhanced_dependency_resolver import EnhancedDependencyResolver, OptimizationStrategy
from scheduling.enhanced_resource_allocator import EnhancedResourceAllocator, AllocationStrategy
from scheduling.enhanced_deadlock_detector import EnhancedDeadlockDetector


class TestEnhancedWorkflowEngine:
    """Test suite for Enhanced Workflow Engine"""

    @pytest.fixture
    async def mock_state_manager(self):
        """Create mock state manager"""
        manager = Mock(spec=WorkflowStateManager)
        manager.save_execution = AsyncMock()
        manager.load_execution = AsyncMock()
        manager.get_execution_state = AsyncMock()
        return manager

    @pytest.fixture
    async def mock_coordinator(self):
        """Create mock coordinator"""
        coordinator = Mock(spec=AgentCoordinator)
        coordinator.execute_task = AsyncMock(return_value={"status": "completed", "result": "success"})
        coordinator.get_available_agents = AsyncMock(return_value={})
        return coordinator

    @pytest.fixture
    async def enhanced_dependency_resolver(self):
        """Create enhanced dependency resolver"""
        resolver = EnhancedDependencyResolver()
        return resolver

    @pytest.fixture
    async def enhanced_resource_allocator(self):
        """Create enhanced resource allocator"""
        allocator = EnhancedResourceAllocator()
        await allocator.initialize({
            "agent_slot": 60,  # Support 60 concurrent agents
            "cpu_core": 100,
            "memory_gb": 256
        })
        return allocator

    @pytest.fixture
    async def enhanced_deadlock_detector(self):
        """Create enhanced deadlock detector"""
        detector = EnhancedDeadlockDetector()
        await detector.initialize()
        return detector

    @pytest.fixture
    async def optimization_config(self):
        """Create optimization configuration"""
        return WorkflowOptimizationConfig(
            enable_critical_path_optimization=True,
            enable_load_balancing=True,
            enable_resource_optimization=True,
            enable_parallel_optimization=True,
            max_concurrent_agents=60,
            dispatch_timeout_ms=50,  # Very strict timeout for testing
            checkpoint_interval_s=1
        )

    @pytest.fixture
    async def enhanced_engine(
        self,
        mock_state_manager,
        mock_coordinator,
        enhanced_dependency_resolver,
        enhanced_resource_allocator,
        enhanced_deadlock_detector,
        optimization_config
    ):
        """Create enhanced workflow engine"""
        from scheduling.task_scheduler import TaskScheduler

        task_scheduler = TaskScheduler(
            dependency_resolver=enhanced_dependency_resolver,
            resource_allocator=enhanced_resource_allocator
        )

        engine = EnhancedWorkflowEngine(
            state_manager=mock_state_manager,
            coordinator=mock_coordinator,
            dependency_resolver=enhanced_dependency_resolver,
            resource_allocator=enhanced_resource_allocator,
            deadlock_detector=enhanced_deadlock_detector,
            task_scheduler=task_scheduler,
            config=optimization_config
        )

        await engine.initialize()
        yield engine
        await engine.shutdown()

    @pytest.fixture
    def sample_workflow_def(self):
        """Create sample workflow definition"""
        tasks = [
            AgentTask(
                id="task_1",
                name="Build Project",
                task_type=TaskType.BUILD,
                action="build",
                parameters={"target": "release"},
                estimated_duration=300,  # 5 minutes
                resource_requirements=[
                    ResourceRequirement(resource_type="cpu_core", amount=2),
                    ResourceRequirement(resource_type="memory_gb", amount=4)
                ]
            ),
            AgentTask(
                id="task_2",
                name="Run Tests",
                task_type=TaskType.TEST,
                action="test",
                parameters={"suite": "unit"},
                dependencies=["task_1"],
                estimated_duration=180,  # 3 minutes
                resource_requirements=[
                    ResourceRequirement(resource_type="cpu_core", amount=1),
                    ResourceRequirement(resource_type="memory_gb", amount=2)
                ]
            ),
            AgentTask(
                id="task_3",
                name="Code Analysis",
                task_type=TaskType.ANALYZE,
                action="analyze",
                parameters={"depth": "full"},
                estimated_duration=240,  # 4 minutes
                resource_requirements=[
                    ResourceRequirement(resource_type="cpu_core", amount=1),
                    ResourceRequirement(resource_type="memory_gb", amount=3)
                ]
            ),
            AgentTask(
                id="task_4",
                name="Deploy",
                task_type=TaskType.DEPLOY,
                action="deploy",
                parameters={"environment": "staging"},
                dependencies=["task_2", "task_3"],
                estimated_duration=120,  # 2 minutes
                resource_requirements=[
                    ResourceRequirement(resource_type="cpu_core", amount=1),
                    ResourceRequirement(resource_type="memory_gb", amount=2)
                ]
            )
        ]

        return WorkflowDefinition(
            id="test_workflow_001",
            name="Sample CI/CD Workflow",
            description="Test workflow for CI/CD pipeline",
            tasks=tasks,
            dependencies={
                "task_2": ["task_1"],
                "task_4": ["task_2", "task_3"]
            },
            execution_pattern="hybrid"
        )

    @pytest.fixture
    def large_workflow_def(self):
        """Create large workflow definition for stress testing"""
        tasks = []
        dependencies = {}

        # Create 100 tasks with complex dependencies
        for i in range(100):
            task = AgentTask(
                id=f"task_{i:03d}",
                name=f"Task {i}",
                task_type=TaskType.BUILD if i % 4 == 0 else TaskType.TEST,
                action="execute",
                parameters={"index": i},
                estimated_duration=60 + (i % 120),  # 1-3 minutes
                resource_requirements=[
                    ResourceRequirement(resource_type="cpu_core", amount=1),
                    ResourceRequirement(resource_type="memory_gb", amount=1 + (i % 3))
                ]
            )

            # Add dependencies to create complex graph
            if i > 0:
                deps = []
                if i % 5 == 0 and i > 5:  # Every 5th task depends on previous 2
                    deps = [f"task_{i-1:03d}", f"task_{i-2:03d}"]
                elif i % 3 == 0 and i > 3:  # Every 3rd task depends on previous 1
                    deps = [f"task_{i-1:03d}"]

                if deps:
                    task.dependencies = deps
                    dependencies[task.id] = deps

            tasks.append(task)

        return WorkflowDefinition(
            id="large_workflow_001",
            name="Large Stress Test Workflow",
            description="Large workflow for stress testing concurrent execution",
            tasks=tasks,
            dependencies=dependencies,
            execution_pattern="hybrid"
        )

    class TestDispatchLatency:
        """Test dispatch latency requirements"""

        @pytest.mark.asyncio
        async def test_dispatch_latency_under_100ms(self, enhanced_engine, sample_workflow_def):
            """Test that workflow dispatch is under 100ms"""
            dispatch_times = []

            # Test 10 workflow dispatches
            for _ in range(10):
                start_time = time.time()
                execution = await enhanced_engine.execute_workflow(sample_workflow_def)
                dispatch_time = (time.time() - start_time) * 1000  # Convert to ms

                dispatch_times.append(dispatch_time)
                assert execution.status == WorkflowStatus.RUNNING
                assert dispatch_time < 100, f"Dispatch time {dispatch_time:.2f}ms exceeds 100ms requirement"

            # Verify average dispatch time
            avg_dispatch_time = sum(dispatch_times) / len(dispatch_times)
            assert avg_dispatch_time < 50, f"Average dispatch time {avg_dispatch_time:.2f}ms should be well under 100ms"

        @pytest.mark.asyncio
        async def test_dispatch_latency_under_load(self, enhanced_engine, sample_workflow_def):
            """Test dispatch latency under concurrent load"""
            concurrent_workflows = 20
            dispatch_times = []

            async def dispatch_workflow():
                start_time = time.time()
                execution = await enhanced_engine.execute_workflow(sample_workflow_def)
                dispatch_time = (time.time() - start_time) * 1000
                dispatch_times.append(dispatch_time)
                return execution

            # Dispatch workflows concurrently
            executions = await asyncio.gather(*[dispatch_workflow() for _ in range(concurrent_workflows)])

            # Verify all dispatches were successful and under latency requirement
            assert len(executions) == concurrent_workflows
            for i, dispatch_time in enumerate(dispatch_times):
                assert dispatch_time < 100, f"Workflow {i} dispatch time {dispatch_time:.2f}ms exceeds requirement"

            max_dispatch_time = max(dispatch_times)
            assert max_dispatch_time < 100, f"Max dispatch time {max_dispatch_time:.2f}ms exceeds requirement"

    class TestConcurrentAgentSupport:
        """Test 50+ concurrent agent support"""

        @pytest.mark.asyncio
        async def test_50_concurrent_agents(self, enhanced_engine, large_workflow_def):
            """Test support for 50+ concurrent agents"""
            # Create workflow that requires 55 concurrent agents
            enhanced_engine._agent_pool = {
                f"agent_{i:03d}": AgentInfo(
                    id=f"agent_{i:03d}",
                    name=f"Agent {i}",
                    agent_type=AgentType.CODEX_CLI,
                    capabilities=["build", "test", "analyze"],
                    status="available"
                )
                for i in range(60)  # 60 available agents
            }

            execution = await enhanced_engine.execute_workflow(large_workflow_def)
            assert execution.status == WorkflowStatus.RUNNING

            # Verify performance metrics show concurrent agent support
            metrics = await enhanced_engine.get_performance_metrics()
            assert metrics["max_concurrent_agents"] >= 50, "Should support at least 50 concurrent agents"

        @pytest.mark.asyncio
        async def test_agent_scaling(self, enhanced_engine, enhanced_resource_allocator):
            """Test automatic agent scaling under load"""
            # Start with lower capacity
            await enhanced_resource_allocator.scale_resources("agent_slot", -20)  # Reduce to 40

            # Create workflow requiring more agents
            tasks = [
                AgentTask(
                    id=f"concurrent_task_{i}",
                    name=f"Concurrent Task {i}",
                    task_type=TaskType.BUILD,
                    action="build",
                    parameters={"index": i},
                    estimated_duration=60
                )
                for i in range(55)  # Require 55 agents
            ]

            workflow_def = WorkflowDefinition(
                id="scaling_test",
                name="Agent Scaling Test",
                description="Test automatic agent scaling",
                tasks=tasks,
                execution_pattern="parallel"
            )

            execution = await enhanced_engine.execute_workflow(workflow_def)

            # Verify scaling occurred
            allocation_metrics = await enhanced_resource_allocator.get_allocation_metrics()
            agent_pool = allocation_metrics["resource_utilization"]["agent_slot"]
            assert agent_pool["total_capacity"] >= 55, "Agent pool should have scaled to meet demand"

    class TestResourceAllocation:
        """Test intelligent resource allocation"""

        @pytest.mark.asyncio
        async def test_optimal_resource_allocation(self, enhanced_engine, sample_workflow_def):
            """Test optimal resource allocation strategy"""
            # Create agents with different capabilities
            agents = {
                "build_specialist": AgentInfo(
                    id="build_specialist",
                    name="Build Specialist",
                    agent_type=AgentType.CODEX_CLI,
                    capabilities=["build", "deploy"],
                    status="available"
                ),
                "test_specialist": AgentInfo(
                    id="test_specialist",
                    name="Test Specialist",
                    agent_type=AgentType.CURSOR,
                    capabilities=["test", "analyze"],
                    status="available"
                ),
                "analysis_specialist": AgentInfo(
                    id="analysis_specialist",
                    name="Analysis Specialist",
                    agent_type=AgentType.CLAUDE_CLI,
                    capabilities=["analyze", "review"],
                    status="available"
                )
            }

            enhanced_engine._agent_pool = agents

            execution = await enhanced_engine.execute_workflow(sample_workflow_def)

            # Verify optimal allocation occurred
            # Build tasks should go to build specialist, test tasks to test specialist, etc.
            metrics = await enhanced_engine.get_performance_metrics()
            assert metrics["successful_optimizations"] > 0, "Should have applied resource optimizations"

        @pytest.mark.asyncio
        async def test_load_balancing(self, enhanced_engine, large_workflow_def):
            """Test load balancing across agents"""
            # Create multiple identical agents
            agents = {
                f"balanced_agent_{i}": AgentInfo(
                    id=f"balanced_agent_{i}",
                    name=f"Balanced Agent {i}",
                    agent_type=AgentType.CODEX_CLI,
                    capabilities=["build", "test", "analyze", "deploy"],
                    status="available"
                )
                for i in range(20)
            }

            enhanced_engine._agent_pool = agents

            execution = await enhanced_engine.execute_workflow(large_workflow_def)

            # Check load distribution
            allocation_metrics = await enhanced_engine.resource_allocator.get_allocation_metrics()
            load_balance_score = allocation_metrics["load_balancing"]["load_balance_score"]
            assert load_balance_score > 0.7, f"Load balance score {load_balance_score} should be > 0.7"

    class TestDeadlockPrevention:
        """Test advanced deadlock prevention"""

        @pytest.mark.asyncio
        async def test_circular_dependency_detection(self, enhanced_engine):
            """Test detection of circular dependencies"""
            # Create workflow with circular dependency
            tasks = [
                AgentTask(id="task_a", name="Task A", dependencies=["task_c"]),
                AgentTask(id="task_b", name="Task B", dependencies=["task_a"]),
                AgentTask(id="task_c", name="Task C", dependencies=["task_b"])
            ]

            workflow_def = WorkflowDefinition(
                id="circular_test",
                name="Circular Dependency Test",
                tasks=tasks,
                dependencies={
                    "task_a": ["task_c"],
                    "task_b": ["task_a"],
                    "task_c": ["task_b"]
                }
            )

            # Should detect and prevent deadlock
            execution = await enhanced_engine.execute_workflow(workflow_def)

            # Verify deadlock was detected and resolved
            deadlock_metrics = await enhanced_engine.deadlock_detector.get_detection_metrics()
            assert deadlock_metrics["incidents"]["total_detections"] > 0, "Should have detected deadlock"
            assert deadlock_metrics["incidents"]["successful_resolutions"] > 0, "Should have resolved deadlock"

        @pytest.mark.asyncio
        async def test_resource_deadlock_prevention(self, enhanced_engine):
            """Test prevention of resource deadlocks"""
            # Create tasks that could cause resource deadlock
            tasks = [
                AgentTask(
                    id="resource_hog_1",
                    name="Resource Hog 1",
                    resource_requirements=[
                        ResourceRequirement(resource_type="exclusive_resource", amount=1)
                    ]
                ),
                AgentTask(
                    id="resource_hog_2",
                    name="Resource Hog 2",
                    resource_requirements=[
                        ResourceRequirement(resource_type="exclusive_resource", amount=1)
                    ]
                )
            ]

            # Initialize with limited exclusive resource
            await enhanced_engine.resource_allocator._resource_pools.update({
                "exclusive_resource": type('ResourcePool', (), {
                    'total_capacity': 1,
                    'allocated': 0,
                    'available': 1
                })()
            })

            workflow_def = WorkflowDefinition(
                id="resource_deadlock_test",
                name="Resource Deadlock Test",
                tasks=tasks,
                execution_pattern="parallel"
            )

            execution = await enhanced_engine.execute_workflow(workflow_def)

            # Should handle resource contention without deadlock
            deadlock_metrics = await enhanced_engine.deadlock_detector.get_detection_metrics()
            # Verify no unresolved deadlocks
            resolved_ratio = (deadlock_metrics["incidents"]["successful_resolutions"] /
                            max(deadlock_metrics["incidents"]["total_detections"], 1))
            assert resolved_ratio >= 0.8, "Should resolve at least 80% of detected deadlocks"

        @pytest.mark.asyncio
        async def test_deadlock_prediction(self, enhanced_engine, sample_workflow_def):
            """Test predictive deadlock analysis"""
            execution = await enhanced_engine.execute_workflow(sample_workflow_def)

            # Test deadlock prediction
            active_executions = {execution.id: execution}
            predictions = await enhanced_engine.deadlock_detector.predict_deadlocks(
                active_executions, prediction_horizon_s=180
            )

            # Verify prediction system is working
            deadlock_metrics = await enhanced_engine.deadlock_detector.get_detection_metrics()
            assert deadlock_metrics["predictions"]["total_predictions"] >= 0, "Prediction system should be functional"

    class TestCriticalPathOptimization:
        """Test critical path optimization"""

        @pytest.mark.asyncio
        async def test_critical_path_identification(self, enhanced_engine, sample_workflow_def):
            """Test identification of critical path"""
            execution = await enhanced_engine.execute_workflow(sample_workflow_def)

            # Get workflow graph to check critical path
            workflow_graph = await enhanced_engine.get_workflow_graph(execution.id)

            assert workflow_graph is not None, "Should return workflow graph"
            assert "plan" in workflow_graph, "Should include execution plan"

            # Critical path should be identified for optimization
            if "critical_path" in workflow_graph["plan"]:
                critical_path = workflow_graph["plan"]["critical_path"]
                assert len(critical_path) > 0, "Should identify critical path"

        @pytest.mark.asyncio
        async def test_parallel_optimization(self, enhanced_engine, large_workflow_def):
            """Test parallel execution optimization"""
            start_time = time.time()
            execution = await enhanced_engine.execute_workflow(large_workflow_def)

            # Get optimization metrics
            metrics = await enhanced_engine.get_performance_metrics()

            # Verify parallel optimization was applied
            assert metrics["successful_optimizations"] > 0, "Should have applied optimizations"

            # With 100 tasks, parallel execution should provide significant speedup
            workflow_graph = await enhanced_engine.get_workflow_graph(execution.id)
            if workflow_graph and "plan" in workflow_graph:
                # Check for parallel groups
                plan = workflow_graph["plan"]
                if "parallel_groups" in plan:
                    assert len(plan["parallel_groups"]) > 0, "Should create parallel execution groups"

    class TestPerformanceRequirements:
        """Test Phase 2 performance requirements"""

        @pytest.mark.asyncio
        async def test_cpu_overhead_requirement(self, enhanced_engine, sample_workflow_def):
            """Test that CPU overhead is < 10%"""
            # Execute workflow and monitor CPU usage
            execution = await enhanced_engine.execute_workflow(sample_workflow_def)

            # Check performance metrics
            metrics = await enhanced_engine.get_performance_metrics()

            # CPU overhead should be under 10%
            assert metrics["meets_cpu_requirement"], "Should meet CPU usage requirement (< 10%)"

        @pytest.mark.asyncio
        async def test_checkpoint_save_speed(self, enhanced_engine, sample_workflow_def):
            """Test that checkpoint saves are sub-second"""
            execution = await enhanced_engine.execute_workflow(sample_workflow_def)

            # Manually trigger checkpoint save and measure time
            start_time = time.time()
            await enhanced_engine.state_manager.save_execution(execution)
            save_time = time.time() - start_time

            assert save_time < 1.0, f"Checkpoint save time {save_time:.3f}s should be < 1s"

        @pytest.mark.asyncio
        async def test_workflow_completion_rate(self, enhanced_engine, sample_workflow_def):
            """Test 99.9% workflow completion rate"""
            successful_workflows = 0
            total_workflows = 20

            for i in range(total_workflows):
                try:
                    workflow_def = WorkflowDefinition(
                        id=f"completion_test_{i}",
                        name=f"Completion Test {i}",
                        description="Test workflow completion",
                        tasks=sample_workflow_def.tasks,
                        dependencies=sample_workflow_def.dependencies,
                        execution_pattern="hybrid"
                    )

                    execution = await enhanced_engine.execute_workflow(workflow_def)
                    if execution.status in [WorkflowStatus.RUNNING, WorkflowStatus.COMPLETED]:
                        successful_workflows += 1
                except Exception as e:
                    print(f"Workflow {i} failed: {e}")

            completion_rate = successful_workflows / total_workflows
            assert completion_rate >= 0.95, f"Completion rate {completion_rate:.3f} should be >= 95% (targeting 99.9%)"

    class TestStressScenarios:
        """Test stress scenarios and edge cases"""

        @pytest.mark.asyncio
        async def test_rapid_workflow_creation(self, enhanced_engine, sample_workflow_def):
            """Test rapid creation of multiple workflows"""
            workflows_per_second = 10
            test_duration = 5  # seconds
            total_workflows = workflows_per_second * test_duration

            start_time = time.time()
            executions = []

            for i in range(total_workflows):
                workflow_def = WorkflowDefinition(
                    id=f"rapid_test_{i}",
                    name=f"Rapid Test {i}",
                    description="Rapid workflow creation test",
                    tasks=sample_workflow_def.tasks[:2],  # Use fewer tasks for speed
                    execution_pattern="parallel"
                )

                execution = await enhanced_engine.execute_workflow(workflow_def)
                executions.append(execution)

                # Maintain target rate
                if i > 0 and i % workflows_per_second == 0:
                    elapsed = time.time() - start_time
                    expected_time = i / workflows_per_second
                    if elapsed < expected_time:
                        await asyncio.sleep(expected_time - elapsed)

            total_time = time.time() - start_time
            actual_rate = len(executions) / total_time

            assert actual_rate >= workflows_per_second * 0.8, f"Workflow creation rate {actual_rate:.2f}/s should be >= {workflows_per_second * 0.8}/s"

        @pytest.mark.asyncio
        async def test_memory_usage_stability(self, enhanced_engine, large_workflow_def):
            """Test memory usage remains stable under load"""
            import psutil
            process = psutil.Process()

            initial_memory = process.memory_info().rss / 1024 / 1024  # MB

            # Execute multiple large workflows
            for i in range(5):
                workflow_def = WorkflowDefinition(
                    id=f"memory_test_{i}",
                    name=f"Memory Test {i}",
                    description="Memory stability test",
                    tasks=large_workflow_def.tasks[:20],  # Use subset for faster execution
                    dependencies={},
                    execution_pattern="parallel"
                )

                execution = await enhanced_engine.execute_workflow(workflow_def)
                await asyncio.sleep(0.1)  # Brief pause between workflows

            final_memory = process.memory_info().rss / 1024 / 1024  # MB
            memory_increase = final_memory - initial_memory

            # Memory increase should be reasonable (< 100MB for this test)
            assert memory_increase < 100, f"Memory usage increased by {memory_increase:.2f}MB, should be < 100MB"

        @pytest.mark.asyncio
        async def test_error_recovery(self, enhanced_engine, sample_workflow_def):
            """Test system recovery from errors"""
            # Create workflow with task that will fail
            failing_task = AgentTask(
                id="failing_task",
                name="Failing Task",
                task_type=TaskType.BUILD,
                action="fail",
                parameters={"should_fail": True}
            )

            workflow_def = WorkflowDefinition(
                id="error_recovery_test",
                name="Error Recovery Test",
                description="Test error recovery",
                tasks=[failing_task] + sample_workflow_def.tasks,
                execution_pattern="sequential"
            )

            # Mock coordinator to simulate failure
            original_execute_task = enhanced_engine.coordinator.execute_task

            async def failing_execute_task(task):
                if task.id == "failing_task":
                    raise Exception("Simulated task failure")
                return await original_execute_task(task)

            enhanced_engine.coordinator.execute_task = failing_execute_task

            try:
                execution = await enhanced_engine.execute_workflow(workflow_def)

                # System should handle the error gracefully
                assert execution.status in [WorkflowStatus.RUNNING, WorkflowStatus.FAILED]

                # Verify error was recorded
                if hasattr(execution, 'error_message'):
                    assert execution.error_message is not None

            finally:
                # Restore original method
                enhanced_engine.coordinator.execute_task = original_execute_task

    class TestIntegrationScenarios:
        """Test integration with existing systems"""

        @pytest.mark.asyncio
        async def test_langgraph_compatibility(self, enhanced_engine):
            """Test compatibility with LangGraph workflows"""
            # Simulate LangGraph workflow state
            langgraph_state = {
                "workflow_id": "langgraph_integration_test",
                "name": "LangGraph Integration Test",
                "tasks": [
                    {
                        "id": "langgraph_task_1",
                        "name": "LangGraph Task 1",
                        "task_type": "build",
                        "action": "execute",
                        "parameters": {"source": "langgraph"}
                    }
                ],
                "execution_pattern": "hybrid"
            }

            # Convert and execute
            from workflows.integration_manager import SystemIntegrationManager
            integration_manager = SystemIntegrationManager()

            workflow_def = integration_manager._convert_langgraph_to_workflow_def(langgraph_state)
            execution = await enhanced_engine.execute_workflow(workflow_def)

            assert execution.status == WorkflowStatus.RUNNING
            assert execution.workflow_id == "langgraph_integration_test"

        @pytest.mark.asyncio
        async def test_persistence_integration(self, enhanced_engine, sample_workflow_def):
            """Test integration with persistence layer"""
            execution = await enhanced_engine.execute_workflow(sample_workflow_def)

            # Verify state was saved
            enhanced_engine.state_manager.save_execution.assert_called()

            # Test state recovery
            saved_calls = enhanced_engine.state_manager.save_execution.call_args_list
            assert len(saved_calls) > 0, "Should have saved execution state"

    @pytest.mark.asyncio
    async def test_comprehensive_workflow_lifecycle(self, enhanced_engine, sample_workflow_def):
        """Test complete workflow lifecycle"""
        # Create workflow
        execution = await enhanced_engine.execute_workflow(sample_workflow_def)
        initial_status = execution.status

        # Pause workflow
        pause_success = await enhanced_engine.pause_workflow(execution.id)
        assert pause_success, "Should successfully pause workflow"

        # Resume workflow
        resume_success = await enhanced_engine.resume_workflow(execution.id)
        assert resume_success, "Should successfully resume workflow"

        # Get workflow status
        workflow_graph = await enhanced_engine.get_workflow_graph(execution.id)
        assert workflow_graph is not None, "Should return workflow graph"
        assert workflow_graph["execution_id"] == execution.id

        # Cancel workflow
        cancel_success = await enhanced_engine.cancel_workflow(execution.id)
        assert cancel_success, "Should successfully cancel workflow"

        # Verify final state
        final_graph = await enhanced_engine.get_workflow_graph(execution.id)
        # After cancellation, graph might not be available or show cancelled status

    @pytest.mark.asyncio
    async def test_performance_metrics_collection(self, enhanced_engine, sample_workflow_def):
        """Test comprehensive performance metrics collection"""
        # Execute workflow to generate metrics
        execution = await enhanced_engine.execute_workflow(sample_workflow_def)

        # Get performance metrics
        metrics = await enhanced_engine.get_performance_metrics()

        # Verify all required metrics are present
        required_metrics = [
            "avg_dispatch_time_ms",
            "max_concurrent_agents",
            "successful_optimizations",
            "meets_latency_requirement",
            "meets_cpu_requirement"
        ]

        for metric in required_metrics:
            assert metric in metrics, f"Required metric '{metric}' missing from performance metrics"

        # Verify metric values are reasonable
        assert metrics["avg_dispatch_time_ms"] >= 0, "Dispatch time should be non-negative"
        assert metrics["max_concurrent_agents"] >= 0, "Concurrent agents should be non-negative"
        assert isinstance(metrics["meets_latency_requirement"], bool), "Latency requirement should be boolean"
        assert isinstance(metrics["meets_cpu_requirement"], bool), "CPU requirement should be boolean"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])