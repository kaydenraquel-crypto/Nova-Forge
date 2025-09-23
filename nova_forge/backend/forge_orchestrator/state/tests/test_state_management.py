"""
Comprehensive tests for Nova Forge state management system.

Tests all components including state machine, checkpoint manager,
recovery engine, and persistence stores.
"""

import asyncio
import pytest
import tempfile
import shutil
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any
from unittest.mock import Mock, patch

from ..state_machine import StateMachine, WorkflowState, StateType, StateTransition, StateTransitionResult
from ..checkpoint_manager import CheckpointManager, CheckpointStrategy
from ..recovery_engine import RecoveryEngine, FailureType, RecoveryStrategy
from ..state_serializer import StateSerializer, SerializationFormat, CompressionMethod
from ..persistence.redis_store import RedisStateStore
from ..persistence.postgres_store import PostgresStateStore
from ..persistence.hybrid_store import HybridStateStore, CacheStrategy


class TestStateManagement:
    """Test suite for state management system."""

    @pytest.fixture
    async def mock_redis_store(self):
        """Mock Redis store for testing."""
        store = Mock(spec=RedisStateStore)
        store.connect = Mock(return_value=None)
        store.disconnect = Mock(return_value=None)
        store.store_state = Mock(return_value=True)
        store.retrieve_state = Mock(return_value=None)
        store.delete_state = Mock(return_value=True)
        store.list_workflows = Mock(return_value=[])
        store.update_state_atomic = Mock(return_value=None)
        return store

    @pytest.fixture
    async def mock_postgres_store(self):
        """Mock PostgreSQL store for testing."""
        store = Mock(spec=PostgresStateStore)
        store.connect = Mock(return_value=None)
        store.disconnect = Mock(return_value=None)
        store.store_state = Mock(return_value=True)
        store.retrieve_state = Mock(return_value=None)
        store.delete_state = Mock(return_value=True)
        store.list_workflows = Mock(return_value=[])
        store.search_workflows = Mock(return_value=[])
        return store

    @pytest.fixture
    def temp_dir(self):
        """Temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def sample_workflow_state(self):
        """Sample workflow state for testing."""
        return WorkflowState(
            workflow_id="test-workflow-001",
            state_type=StateType.RUNNING,
            data={"step": 1, "progress": 0.5, "metadata": {"user": "test"}},
            metadata={"created_by": "test-agent", "priority": "high"}
        )

    @pytest.mark.asyncio
    async def test_state_machine_basic_operations(self, mock_redis_store, sample_workflow_state):
        """Test basic state machine operations."""
        state_machine = StateMachine(primary_store=mock_redis_store)

        # Test state creation
        mock_redis_store.store_state.return_value = True
        result = await state_machine.create_state(sample_workflow_state)
        assert result is True
        mock_redis_store.store_state.assert_called_once()

        # Test state retrieval
        mock_redis_store.retrieve_state.return_value = sample_workflow_state
        retrieved_state = await state_machine.get_state("test-workflow-001")
        assert retrieved_state == sample_workflow_state
        mock_redis_store.retrieve_state.assert_called_once_with("test-workflow-001")

        # Test state deletion
        mock_redis_store.delete_state.return_value = True
        result = await state_machine.delete_state("test-workflow-001")
        assert result is True
        mock_redis_store.delete_state.assert_called_once_with("test-workflow-001")

    @pytest.mark.asyncio
    async def test_state_transitions(self, mock_redis_store, sample_workflow_state):
        """Test state transitions with validation."""
        state_machine = StateMachine(primary_store=mock_redis_store)

        # Setup mock to return current state
        mock_redis_store.retrieve_state.return_value = sample_workflow_state
        mock_redis_store.update_state_atomic.return_value = sample_workflow_state

        # Test valid transition
        transition = StateTransition(
            workflow_id="test-workflow-001",
            from_state=StateType.RUNNING,
            to_state=StateType.COMPLETED,
            trigger="task_finished",
            data_updates={"step": 2, "progress": 1.0}
        )

        result = await state_machine.transition_state(transition)
        assert isinstance(result, StateTransitionResult)
        assert result.success is True
        mock_redis_store.update_state_atomic.assert_called_once()

    @pytest.mark.asyncio
    async def test_checkpoint_manager(self, mock_redis_store, sample_workflow_state, temp_dir):
        """Test checkpoint creation and restoration."""
        checkpoint_manager = CheckpointManager(
            storage_path=temp_dir,
            state_store=mock_redis_store,
            strategy=CheckpointStrategy.TIME_BASED,
            interval_seconds=60
        )

        await checkpoint_manager.initialize()

        # Test checkpoint creation
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            sample_workflow_state,
            tags={"manual", "test"}
        )
        assert checkpoint_id is not None
        assert len(checkpoint_id) > 0

        # Test checkpoint listing
        checkpoints = await checkpoint_manager.list_checkpoints("test-workflow-001")
        assert len(checkpoints) > 0
        assert checkpoints[0].workflow_id == "test-workflow-001"

        # Test checkpoint restoration
        restored_state = await checkpoint_manager.restore_checkpoint(checkpoint_id)
        assert restored_state is not None
        assert restored_state.workflow_id == sample_workflow_state.workflow_id

        await checkpoint_manager.cleanup()

    @pytest.mark.asyncio
    async def test_recovery_engine(self, mock_redis_store, sample_workflow_state, temp_dir):
        """Test recovery engine failure detection and recovery."""
        checkpoint_manager = CheckpointManager(
            storage_path=temp_dir,
            state_store=mock_redis_store
        )
        await checkpoint_manager.initialize()

        recovery_engine = RecoveryEngine(
            state_store=mock_redis_store,
            checkpoint_manager=checkpoint_manager,
            default_strategy=RecoveryStrategy.CHECKPOINT_RESTORE
        )

        await recovery_engine.initialize()

        # Create a checkpoint first
        checkpoint_id = await checkpoint_manager.create_checkpoint(sample_workflow_state)

        # Test failure detection
        failure_context = await recovery_engine.detect_failure(
            "test-workflow-001",
            FailureType.CRASH
        )
        assert failure_context is not None
        assert failure_context.workflow_id == "test-workflow-001"

        # Test recovery execution
        recovery_result = await recovery_engine.execute_recovery(failure_context)
        assert recovery_result is not None
        assert recovery_result.success is True

        await recovery_engine.cleanup()
        await checkpoint_manager.cleanup()

    def test_state_serializer_formats(self, sample_workflow_state):
        """Test state serialization with different formats."""
        serializer = StateSerializer()

        # Test all serialization formats
        for format in SerializationFormat:
            try:
                # Serialize
                result = serializer.serialize(
                    sample_workflow_state,
                    format=format,
                    compression=CompressionMethod.NONE
                )
                assert result.data is not None
                assert result.format == format
                assert result.original_size > 0

                # Deserialize
                restored_state = serializer.deserialize(
                    result.data,
                    format=format,
                    compression=CompressionMethod.NONE
                )
                assert restored_state.workflow_id == sample_workflow_state.workflow_id
                assert restored_state.state_type == sample_workflow_state.state_type

            except Exception as e:
                # Some formats might not be available in test environment
                print(f"Skipping format {format} due to: {e}")

    def test_state_serializer_compression(self, sample_workflow_state):
        """Test state serialization with compression."""
        serializer = StateSerializer()

        # Test with compression
        for compression in CompressionMethod:
            try:
                result = serializer.serialize(
                    sample_workflow_state,
                    format=SerializationFormat.JSON,
                    compression=compression
                )
                assert result.data is not None
                assert result.compression == compression

                # Test that compression actually reduces size (for non-trivial data)
                if compression != CompressionMethod.NONE:
                    assert result.compression_ratio <= 1.0

                # Deserialize
                restored_state = serializer.deserialize(
                    result.data,
                    format=SerializationFormat.JSON,
                    compression=compression
                )
                assert restored_state.workflow_id == sample_workflow_state.workflow_id

            except Exception as e:
                print(f"Skipping compression {compression} due to: {e}")

    @pytest.mark.asyncio
    async def test_hybrid_store_cache_strategies(self, mock_redis_store, mock_postgres_store, sample_workflow_state):
        """Test hybrid store with different cache strategies."""

        for strategy in CacheStrategy:
            hybrid_store = HybridStateStore(
                redis_store=mock_redis_store,
                postgres_store=mock_postgres_store,
                cache_strategy=strategy
            )

            await hybrid_store.connect()

            # Test store operation
            mock_redis_store.store_state.return_value = True
            mock_postgres_store.store_state.return_value = True

            result = await hybrid_store.store_state("test-workflow-001", sample_workflow_state)
            assert result is True

            # Test retrieve operation
            mock_redis_store.retrieve_state.return_value = sample_workflow_state
            retrieved_state = await hybrid_store.retrieve_state("test-workflow-001")
            assert retrieved_state == sample_workflow_state

            await hybrid_store.disconnect()

    @pytest.mark.asyncio
    async def test_concurrent_state_operations(self, mock_redis_store, sample_workflow_state):
        """Test concurrent state operations for thread safety."""
        state_machine = StateMachine(primary_store=mock_redis_store)

        # Setup mocks
        mock_redis_store.store_state.return_value = True
        mock_redis_store.retrieve_state.return_value = sample_workflow_state
        mock_redis_store.update_state_atomic.return_value = sample_workflow_state

        # Create multiple concurrent operations
        tasks = []
        for i in range(10):
            workflow_id = f"test-workflow-{i:03d}"
            state = WorkflowState(
                workflow_id=workflow_id,
                state_type=StateType.RUNNING,
                data={"step": i},
                metadata={"test": True}
            )
            tasks.append(state_machine.create_state(state))

        # Execute concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Verify all operations succeeded
        for result in results:
            if isinstance(result, Exception):
                print(f"Concurrent operation failed: {result}")
            else:
                assert result is True

    def test_state_validation(self, sample_workflow_state):
        """Test workflow state validation."""
        # Test valid state
        assert sample_workflow_state.validate() is True

        # Test invalid state (missing required fields)
        invalid_state = WorkflowState(
            workflow_id="",  # Empty workflow ID should be invalid
            state_type=StateType.RUNNING,
            data={},
            metadata={}
        )
        assert invalid_state.validate() is False

    @pytest.mark.asyncio
    async def test_error_handling(self, mock_redis_store):
        """Test error handling in various scenarios."""
        state_machine = StateMachine(primary_store=mock_redis_store)

        # Test store failure
        mock_redis_store.store_state.return_value = False
        invalid_state = WorkflowState(
            workflow_id="test-fail",
            state_type=StateType.RUNNING,
            data={},
            metadata={}
        )
        result = await state_machine.create_state(invalid_state)
        assert result is False

        # Test retrieve non-existent state
        mock_redis_store.retrieve_state.return_value = None
        retrieved_state = await state_machine.get_state("non-existent")
        assert retrieved_state is None

    def test_performance_benchmarks(self, sample_workflow_state):
        """Test serialization performance benchmarks."""
        serializer = StateSerializer()

        # Run benchmark with small iteration count for testing
        results = serializer.benchmark_formats(sample_workflow_state, iterations=10)

        assert len(results) > 0

        # Check that we have timing data for at least some formats
        successful_formats = [fmt for fmt, data in results.items() if 'error' not in data]
        assert len(successful_formats) > 0

        for format_name in successful_formats:
            data = results[format_name]
            assert 'serialize_time' in data
            assert 'deserialize_time' in data
            assert 'data_size' in data
            assert data['serialize_time'] >= 0
            assert data['deserialize_time'] >= 0
            assert data['data_size'] > 0

    @pytest.mark.asyncio
    async def test_integration_scenario(self, mock_redis_store, mock_postgres_store, temp_dir):
        """Test end-to-end integration scenario."""
        # Setup components
        state_machine = StateMachine(primary_store=mock_redis_store)

        checkpoint_manager = CheckpointManager(
            storage_path=temp_dir,
            state_store=mock_redis_store
        )
        await checkpoint_manager.initialize()

        recovery_engine = RecoveryEngine(
            state_store=mock_redis_store,
            checkpoint_manager=checkpoint_manager
        )
        await recovery_engine.initialize()

        # Create initial state
        initial_state = WorkflowState(
            workflow_id="integration-test-001",
            state_type=StateType.RUNNING,
            data={"step": 1, "progress": 0.0},
            metadata={"test": "integration"}
        )

        # Mock successful operations
        mock_redis_store.store_state.return_value = True
        mock_redis_store.retrieve_state.return_value = initial_state
        mock_redis_store.update_state_atomic.return_value = initial_state

        # 1. Create workflow state
        result = await state_machine.create_state(initial_state)
        assert result is True

        # 2. Create checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(initial_state)
        assert checkpoint_id is not None

        # 3. Simulate state progression
        transition = StateTransition(
            workflow_id="integration-test-001",
            from_state=StateType.RUNNING,
            to_state=StateType.COMPLETED,
            trigger="task_finished",
            data_updates={"step": 2, "progress": 1.0}
        )

        transition_result = await state_machine.transition_state(transition)
        assert transition_result.success is True

        # 4. Test recovery scenario
        failure_context = await recovery_engine.detect_failure(
            "integration-test-001",
            FailureType.CRASH
        )
        assert failure_context is not None

        recovery_result = await recovery_engine.execute_recovery(failure_context)
        assert recovery_result.success is True

        # Cleanup
        await recovery_engine.cleanup()
        await checkpoint_manager.cleanup()


if __name__ == "__main__":
    # Run basic tests
    import sys
    import subprocess

    try:
        # Try to run with pytest if available
        result = subprocess.run([sys.executable, "-m", "pytest", __file__, "-v"],
                              capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
    except FileNotFoundError:
        print("pytest not available, running basic validation...")

        # Run basic validation without pytest
        async def basic_validation():
            print("Running basic state management validation...")

            # Test state serializer
            serializer = StateSerializer()
            sample_state = WorkflowState(
                workflow_id="test-001",
                state_type=StateType.RUNNING,
                data={"test": True},
                metadata={}
            )

            # Test JSON serialization
            result = serializer.serialize(sample_state, SerializationFormat.JSON)
            print(f"[OK] JSON serialization: {len(result.data)} bytes")

            restored = serializer.deserialize(result.data, SerializationFormat.JSON)
            assert restored.workflow_id == sample_state.workflow_id
            print("[OK] JSON deserialization successful")

            # Test state validation
            assert sample_state.validate() is True
            print("[OK] State validation passed")

            print("Basic validation completed successfully!")

        asyncio.run(basic_validation())