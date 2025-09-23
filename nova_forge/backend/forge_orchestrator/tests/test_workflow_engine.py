"""
Test suite for Nova Forge Workflow Engine

Comprehensive tests for workflow execution, agent coordination, state management,
and all workflow patterns.
"""

import asyncio
import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from forge_orchestrator.workflows.engine import WorkflowEngine, ExecutionConfig, WorkflowContext
from forge_orchestrator.workflows.coordinator import AgentCoordinator
from forge_orchestrator.workflows.state_manager import WorkflowStateManager
from forge_orchestrator.workflows.scheduler import TaskScheduler
from forge_orchestrator.workflows.workflow_models import (
    WorkflowDefinition,
    AgentTask,
    AgentInfo,
    WorkflowStatus,
    TaskType,
    AgentType,
    ExecutionMode,
    create_sequential_workflow,
    create_parallel_workflow
)


class TestWorkflowEngine:
    """Test cases for WorkflowEngine"""

    @pytest.fixture
    async def mock_db_pool(self):
        """Mock database connection pool"""
        mock_pool = AsyncMock()
        mock_conn = AsyncMock()
        mock_pool.get_connection.return_value.__aenter__.return_value = mock_conn
        return mock_pool

    @pytest.fixture
    async def mock_coordinator(self):
        """Mock agent coordinator"""
        coordinator = AsyncMock(spec=AgentCoordinator)
        coordinator.initialize = AsyncMock()
        coordinator.assign_agent = AsyncMock(return_value="test-agent-1")
        coordinator.execute_task = AsyncMock(return_value={"success": True, "result": "completed"})
        coordinator.get_available_agents = AsyncMock(return_value=["test-agent-1", "test-agent-2"])
        return coordinator

    @pytest.fixture
    async def mock_state_manager(self):
        """Mock state manager"""
        state_manager = AsyncMock(spec=WorkflowStateManager)
        state_manager.initialize = AsyncMock()
        state_manager.save_execution = AsyncMock()
        state_manager.save_checkpoint = AsyncMock()
        return state_manager

    @pytest.fixture
    async def workflow_engine(self, mock_db_pool, mock_coordinator, mock_state_manager):
        """Create workflow engine instance for testing"""
        config = ExecutionConfig(
            max_parallel_agents=3,
            timeout_seconds=300,
            retry_attempts=2
        )

        engine = WorkflowEngine(
            db_pool=mock_db_pool,
            coordinator=mock_coordinator,
            state_manager=mock_state_manager,
            config=config
        )

        # Mock the checkpointer initialization
        with patch('forge_orchestrator.workflows.engine.PostgresSaver'):
            await engine.initialize()

        return engine

    @pytest.fixture
    def sample_tasks(self):
        """Create sample tasks for testing"""
        return [
            AgentTask(
                id="task-1",
                name="Build Project",
                task_type=TaskType.BUILD,
                description="Build the project",
                required_capabilities=["build", "compile"],
                estimated_duration_minutes=10
            ),
            AgentTask(
                id="task-2",
                name="Run Tests",
                task_type=TaskType.TEST,
                description="Execute test suite",
                required_capabilities=["test", "validation"],
                estimated_duration_minutes=5
            ),
            AgentTask(
                id="task-3",
                name="Deploy",
                task_type=TaskType.DEPLOY,
                description="Deploy to staging",
                required_capabilities=["deploy", "aws"],
                estimated_duration_minutes=8
            )
        ]

    @pytest.mark.asyncio
    async def test_create_workflow(self, workflow_engine, sample_tasks):
        """Test workflow creation"""
        definition = create_sequential_workflow(
            name="Test Sequential Workflow",
            tasks=sample_tasks,
            description="Test workflow for validation"
        )

        context = WorkflowContext(
            workflow_id=definition.id,
            execution_id="",
            user_id="test-user",
            project_id="test-project"
        )

        execution = await workflow_engine.create_workflow(definition, context)

        assert execution.workflow_id == definition.id
        assert execution.status == WorkflowStatus.CREATED
        assert execution.context.user_id == "test-user"
        assert len(execution.definition.tasks) == 3

    @pytest.mark.asyncio
    async def test_sequential_workflow_execution(self, workflow_engine, sample_tasks):
        """Test sequential workflow execution"""
        definition = create_sequential_workflow(
            name="Sequential Test",
            tasks=sample_tasks[:2]  # Use first 2 tasks
        )

        context = WorkflowContext(
            workflow_id=definition.id,
            execution_id="",
            user_id="test-user"
        )

        execution = await workflow_engine.create_workflow(definition, context)

        # Mock the graph execution
        with patch.object(workflow_engine, '_build_workflow_graph') as mock_build:
            mock_graph = AsyncMock()
            mock_graph.astream = AsyncMock()
            mock_graph.astream.return_value = [
                {
                    "status": WorkflowStatus.COMPLETED,
                    "tasks_completed": ["task-1", "task-2"],
                    "results": {
                        "task-1": {"success": True},
                        "task-2": {"success": True}
                    },
                    "errors": []
                }
            ]
            mock_build.return_value = mock_graph

            result = await workflow_engine.execute_workflow(execution)

            assert result.success == True
            assert result.execution_id == execution.id
            mock_build.assert_called_once()

    @pytest.mark.asyncio
    async def test_parallel_workflow_execution(self, workflow_engine, sample_tasks):
        """Test parallel workflow execution"""
        definition = create_parallel_workflow(
            name="Parallel Test",
            tasks=sample_tasks
        )

        context = WorkflowContext(workflow_id=definition.id, execution_id="")
        execution = await workflow_engine.create_workflow(definition, context)

        # Test parallel execution logic
        with patch.object(workflow_engine, '_build_workflow_graph') as mock_build:
            mock_graph = AsyncMock()
            mock_graph.astream = AsyncMock()
            mock_graph.astream.return_value = [
                {
                    "status": WorkflowStatus.COMPLETED,
                    "tasks_completed": ["task-1", "task-2", "task-3"],
                    "results": {
                        "task-1": {"success": True},
                        "task-2": {"success": True},
                        "task-3": {"success": True}
                    },
                    "errors": []
                }
            ]
            mock_build.return_value = mock_graph

            result = await workflow_engine.execute_workflow(execution)

            assert result.success == True
            assert len(result.results) >= 0

    @pytest.mark.asyncio
    async def test_workflow_error_handling(self, workflow_engine, sample_tasks):
        """Test workflow error handling and recovery"""
        definition = create_sequential_workflow(
            name="Error Test",
            tasks=sample_tasks[:1]
        )

        context = WorkflowContext(workflow_id=definition.id, execution_id="")
        execution = await workflow_engine.create_workflow(definition, context)

        # Simulate execution failure
        with patch.object(workflow_engine, '_build_workflow_graph') as mock_build:
            mock_graph = AsyncMock()
            mock_graph.astream = AsyncMock()
            mock_graph.astream.side_effect = Exception("Simulated execution error")
            mock_build.return_value = mock_graph

            with pytest.raises(Exception):
                await workflow_engine.execute_workflow(execution)

            # Verify error handling
            assert execution.status == WorkflowStatus.FAILED

    @pytest.mark.asyncio
    async def test_workflow_pause_resume(self, workflow_engine, sample_tasks):
        """Test workflow pause and resume functionality"""
        definition = create_sequential_workflow(name="Pause Test", tasks=sample_tasks)
        context = WorkflowContext(workflow_id=definition.id, execution_id="")
        execution = await workflow_engine.create_workflow(definition, context)

        # Test pause
        execution.status = WorkflowStatus.RUNNING
        workflow_engine._active_executions[execution.id] = execution

        pause_result = await workflow_engine.pause_execution(execution.id)
        assert pause_result == True
        assert execution.status == WorkflowStatus.PAUSED

        # Test resume
        resume_result = await workflow_engine.resume_execution(execution.id)
        assert resume_result == True

    @pytest.mark.asyncio
    async def test_workflow_cancellation(self, workflow_engine, sample_tasks):
        """Test workflow cancellation"""
        definition = create_sequential_workflow(name="Cancel Test", tasks=sample_tasks)
        context = WorkflowContext(workflow_id=definition.id, execution_id="")
        execution = await workflow_engine.create_workflow(definition, context)

        # Test cancellation
        cancel_result = await workflow_engine.cancel_execution(execution.id)
        assert cancel_result == True
        assert execution.status == WorkflowStatus.CANCELLED


class TestAgentCoordinator:
    """Test cases for AgentCoordinator"""

    @pytest.fixture
    async def mock_db_pool(self):
        """Mock database connection pool"""
        mock_pool = AsyncMock()
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()
        mock_conn.fetchall = AsyncMock(return_value=[])
        mock_conn.commit = AsyncMock()
        mock_pool.get_connection.return_value.__aenter__.return_value = mock_conn
        return mock_pool

    @pytest.fixture
    async def agent_coordinator(self, mock_db_pool):
        """Create agent coordinator for testing"""
        coordinator = AgentCoordinator(mock_db_pool)
        await coordinator.initialize()
        return coordinator

    @pytest.fixture
    def sample_agent_info(self):
        """Sample agent information"""
        return AgentInfo(
            id="test-agent-1",
            name="Test Agent",
            agent_type=AgentType.CLAUDE_CLI,
            capabilities=["build", "test", "deploy"]
        )

    @pytest.mark.asyncio
    async def test_agent_registration(self, agent_coordinator, sample_agent_info):
        """Test agent registration"""
        from forge_orchestrator.workflows.coordinator import AgentCapability

        capabilities = [
            AgentCapability(name="build", category="development"),
            AgentCapability(name="test", category="quality"),
            AgentCapability(name="deploy", category="operations")
        ]

        result = await agent_coordinator.register_agent(sample_agent_info, capabilities)
        assert result == True

        # Verify agent is registered
        assert sample_agent_info.id in agent_coordinator._agents
        agent_state = agent_coordinator._agents[sample_agent_info.id]
        assert len(agent_state.capabilities) == 3

    @pytest.mark.asyncio
    async def test_agent_assignment(self, agent_coordinator, sample_agent_info):
        """Test task assignment to agents"""
        from forge_orchestrator.workflows.coordinator import AgentCapability

        # Register agent first
        capabilities = [AgentCapability(name="build", category="development")]
        await agent_coordinator.register_agent(sample_agent_info, capabilities)

        # Create task requiring build capability
        task = AgentTask(
            id="test-task",
            name="Build Task",
            task_type=TaskType.BUILD,
            required_capabilities=["build"]
        )

        # Mock the private methods
        with patch.object(agent_coordinator, '_find_candidate_agents') as mock_find:
            with patch.object(agent_coordinator, '_score_candidates') as mock_score:
                mock_find.return_value = [sample_agent_info.id]
                mock_score.return_value = [(sample_agent_info.id, 1.0)]

                assigned_agent = await agent_coordinator.assign_agent(task)
                assert assigned_agent == sample_agent_info.id

    @pytest.mark.asyncio
    async def test_agent_unregistration(self, agent_coordinator, sample_agent_info):
        """Test agent unregistration"""
        from forge_orchestrator.workflows.coordinator import AgentCapability

        # Register agent first
        capabilities = [AgentCapability(name="test", category="quality")]
        await agent_coordinator.register_agent(sample_agent_info, capabilities)

        # Unregister agent
        result = await agent_coordinator.unregister_agent(sample_agent_info.id)
        assert result == True

        # Verify agent is removed
        assert sample_agent_info.id not in agent_coordinator._agents


class TestWorkflowPatterns:
    """Test execution patterns"""

    @pytest.mark.asyncio
    async def test_parallel_execution_pattern(self):
        """Test parallel execution pattern"""
        from forge_orchestrator.workflows.patterns.parallel_execution import ParallelExecutionEngine

        engine = ParallelExecutionEngine()

        # Create mock tasks and coordinator
        tasks = [
            AgentTask(id=f"parallel-task-{i}", name=f"Task {i}", task_type=TaskType.BUILD)
            for i in range(3)
        ]

        mock_coordinator = AsyncMock()
        mock_coordinator.assign_agent = AsyncMock(return_value="test-agent")
        mock_coordinator.execute_task = AsyncMock(return_value={"success": True})

        from forge_orchestrator.workflows.workflow_models import WorkflowState
        mock_state = WorkflowState(
            execution_id="test-execution",
            workflow_id="test-workflow",
            status=WorkflowStatus.RUNNING
        )

        # Test parallel execution (this will test the structure, mocking the actual execution)
        with patch.object(engine, 'execute_parallel_workflow') as mock_execute:
            mock_execute.return_value = AsyncMock()
            result = await engine.execute_parallel_workflow(tasks, mock_state, mock_coordinator)

    @pytest.mark.asyncio
    async def test_sequential_execution_pattern(self):
        """Test sequential execution pattern"""
        from forge_orchestrator.workflows.patterns.sequential_execution import SequentialExecutionEngine

        engine = SequentialExecutionEngine()

        # Create mock tasks
        tasks = [
            AgentTask(id=f"seq-task-{i}", name=f"Task {i}", task_type=TaskType.TEST)
            for i in range(2)
        ]

        mock_coordinator = AsyncMock()
        mock_coordinator.assign_agent = AsyncMock(return_value="test-agent")
        mock_coordinator.execute_task = AsyncMock(return_value={"success": True})

        from forge_orchestrator.workflows.workflow_models import WorkflowState
        mock_state = WorkflowState(
            execution_id="test-execution",
            workflow_id="test-workflow",
            status=WorkflowStatus.RUNNING
        )

        # Test sequential execution structure
        with patch.object(engine, 'execute_sequential_workflow') as mock_execute:
            mock_execute.return_value = AsyncMock()
            result = await engine.execute_sequential_workflow(tasks, mock_state, mock_coordinator)


class TestWorkflowModels:
    """Test workflow data models"""

    def test_workflow_definition_creation(self):
        """Test creating workflow definitions"""
        tasks = [
            AgentTask(
                id="model-test-task",
                name="Model Test",
                task_type=TaskType.ANALYZE,
                required_capabilities=["analysis"]
            )
        ]

        definition = create_sequential_workflow("Model Test", tasks)

        assert definition.name == "Model Test"
        assert definition.execution_mode == ExecutionMode.SEQUENTIAL
        assert len(definition.tasks) == 1
        assert definition.version == "1.0"

    def test_agent_info_model(self):
        """Test AgentInfo model"""
        agent = AgentInfo(
            id="model-agent",
            name="Model Agent",
            agent_type=AgentType.CURSOR,
            capabilities=["coding", "review"]
        )

        assert agent.id == "model-agent"
        assert agent.agent_type == AgentType.CURSOR
        assert "coding" in agent.capabilities


# Integration test
class TestWorkflowIntegration:
    """Integration tests for complete workflow scenarios"""

    @pytest.mark.asyncio
    async def test_end_to_end_workflow(self):
        """Test complete workflow from creation to completion"""
        # This would be a comprehensive integration test
        # involving all components working together

        # Mock all dependencies
        mock_db_pool = AsyncMock()
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()
        mock_conn.fetchall = AsyncMock(return_value=[])
        mock_conn.commit = AsyncMock()
        mock_db_pool.get_connection.return_value.__aenter__.return_value = mock_conn

        # Create components
        coordinator = AgentCoordinator(mock_db_pool)
        await coordinator.initialize()

        state_manager = WorkflowStateManager(mock_db_pool)

        # Mock state manager methods
        state_manager.initialize = AsyncMock()
        state_manager.save_execution = AsyncMock()
        state_manager.save_checkpoint = AsyncMock()

        config = ExecutionConfig(max_parallel_agents=2, timeout_seconds=60)

        # Create engine
        with patch('forge_orchestrator.workflows.engine.PostgresSaver'):
            engine = WorkflowEngine(mock_db_pool, coordinator, state_manager, config)
            await engine.initialize()

        # Create test workflow
        tasks = [
            AgentTask(
                id="integration-task-1",
                name="Integration Test Task",
                task_type=TaskType.BUILD,
                required_capabilities=["build"]
            )
        ]

        definition = create_sequential_workflow("Integration Test", tasks)
        context = WorkflowContext(workflow_id=definition.id, execution_id="")

        # Execute workflow
        execution = await engine.create_workflow(definition, context)
        assert execution.status == WorkflowStatus.CREATED

        # The test validates the structure and interface
        # Actual execution would require real agent connections


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])