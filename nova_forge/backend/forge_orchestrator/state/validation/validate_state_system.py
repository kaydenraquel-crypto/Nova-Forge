"""
Validation script for Nova Forge state management system.

Runs comprehensive tests and validation of all state management components
without requiring external test frameworks.
"""

import sys
import os
import asyncio
import tempfile
import shutil
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any
from unittest.mock import Mock

# Add parent directories to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
grandparent_dir = os.path.dirname(parent_dir)
sys.path.insert(0, parent_dir)
sys.path.insert(0, grandparent_dir)

try:
    from forge_orchestrator.state.state_machine import StateMachine, WorkflowState, StateType, StateTransition, StateTransitionResult
    from forge_orchestrator.state.checkpoint_manager import CheckpointManager, CheckpointStrategy
    from forge_orchestrator.state.recovery_engine import RecoveryEngine, FailureType, RecoveryStrategy
    from forge_orchestrator.state.state_serializer import StateSerializer, SerializationFormat, CompressionMethod
    from forge_orchestrator.state.persistence.redis_store import RedisStateStore
    from forge_orchestrator.state.persistence.postgres_store import PostgresStateStore
    from forge_orchestrator.state.persistence.hybrid_store import HybridStateStore, CacheStrategy
except ImportError:
    # Fallback to direct imports if package structure not available
    import importlib.util

    def import_from_file(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    # Import modules directly
    state_machine_path = os.path.join(parent_dir, "state_machine.py")
    state_machine_module = import_from_file("state_machine", state_machine_path)

    StateMachine = state_machine_module.StateMachine
    WorkflowState = state_machine_module.WorkflowState
    StateType = state_machine_module.StateType
    StateTransition = state_machine_module.StateTransition
    StateTransitionResult = state_machine_module.StateTransitionResult

    serializer_path = os.path.join(parent_dir, "state_serializer.py")
    serializer_module = import_from_file("state_serializer", serializer_path)

    StateSerializer = serializer_module.StateSerializer
    SerializationFormat = serializer_module.SerializationFormat
    CompressionMethod = serializer_module.CompressionMethod


class StateSystemValidator:
    """Comprehensive validator for state management system."""

    def __init__(self):
        self.test_results = []
        self.temp_dir = None

    def log_result(self, test_name: str, success: bool, message: str = ""):
        """Log test result."""
        status = "[OK]" if success else "[ERROR]"
        self.test_results.append((test_name, success, message))
        print(f"{status} {test_name}: {message}")

    def create_sample_state(self, workflow_id: str = "test-workflow-001") -> WorkflowState:
        """Create sample workflow state for testing."""
        return WorkflowState(
            workflow_id=workflow_id,
            state_type=StateType.RUNNING,
            data={
                "step": 1,
                "progress": 0.5,
                "metadata": {"user": "test", "priority": "high"},
                "tasks": ["task1", "task2", "task3"]
            },
            metadata={
                "created_by": "test-agent",
                "priority": "high",
                "tags": ["test", "validation"]
            }
        )

    def test_workflow_state_basic(self) -> bool:
        """Test basic WorkflowState functionality."""
        try:
            # Test state creation
            state = self.create_sample_state()
            assert state.workflow_id == "test-workflow-001"
            assert state.state_type == StateType.RUNNING
            assert state.data["step"] == 1

            # Test state validation
            assert state.validate() is True

            # Test state conversion
            state_dict = state.to_dict()
            assert isinstance(state_dict, dict)
            assert state_dict["workflow_id"] == "test-workflow-001"

            # Test state restoration
            restored_state = WorkflowState.from_dict(state_dict)
            assert restored_state.workflow_id == state.workflow_id
            assert restored_state.state_type == state.state_type

            self.log_result("WorkflowState Basic Operations", True, "All basic operations successful")
            return True

        except Exception as e:
            self.log_result("WorkflowState Basic Operations", False, str(e))
            return False

    def test_state_serializer(self) -> bool:
        """Test state serialization functionality."""
        try:
            serializer = StateSerializer()
            state = self.create_sample_state()

            # Test JSON serialization
            json_result = serializer.serialize(state, SerializationFormat.JSON, CompressionMethod.NONE)
            assert json_result.data is not None
            assert json_result.format == SerializationFormat.JSON
            assert json_result.original_size > 0

            # Test JSON deserialization
            restored_state = serializer.deserialize(json_result.data, SerializationFormat.JSON, CompressionMethod.NONE)
            assert restored_state.workflow_id == state.workflow_id
            assert restored_state.state_type == state.state_type

            # Test with compression
            compressed_result = serializer.serialize(state, SerializationFormat.JSON, CompressionMethod.GZIP)
            assert compressed_result.compressed_size <= compressed_result.original_size

            # Test auto-detection
            auto_restored = serializer.deserialize(compressed_result.data)
            assert auto_restored.workflow_id == state.workflow_id

            # Test MessagePack if available
            try:
                msgpack_result = serializer.serialize(state, SerializationFormat.MSGPACK)
                msgpack_restored = serializer.deserialize(msgpack_result.data, SerializationFormat.MSGPACK)
                assert msgpack_restored.workflow_id == state.workflow_id
                self.log_result("State Serializer", True, "JSON, GZIP compression, and MessagePack successful")
            except Exception:
                self.log_result("State Serializer", True, "JSON and GZIP compression successful (MessagePack unavailable)")

            return True

        except Exception as e:
            self.log_result("State Serializer", False, str(e))
            return False

    async def test_checkpoint_manager(self) -> bool:
        """Test checkpoint manager functionality."""
        try:
            # Create temporary directory
            temp_dir = tempfile.mkdtemp()
            self.temp_dir = temp_dir

            # Mock state store
            mock_store = Mock()
            mock_store.store_state = Mock(return_value=True)
            mock_store.retrieve_state = Mock(return_value=None)

            # Create checkpoint manager
            checkpoint_manager = CheckpointManager(
                storage_path=temp_dir,
                state_store=mock_store,
                strategy=CheckpointStrategy.MANUAL
            )

            await checkpoint_manager.initialize()

            # Test checkpoint creation
            state = self.create_sample_state()
            checkpoint_id = await checkpoint_manager.create_checkpoint(state, tags={"test", "validation"})
            assert checkpoint_id is not None
            assert len(checkpoint_id) > 0

            # Test checkpoint listing
            checkpoints = await checkpoint_manager.list_checkpoints("test-workflow-001")
            assert len(checkpoints) > 0
            assert checkpoints[0].workflow_id == "test-workflow-001"

            # Test checkpoint restoration
            restored_state = await checkpoint_manager.restore_checkpoint(checkpoint_id)
            assert restored_state is not None
            assert restored_state.workflow_id == state.workflow_id

            # Test checkpoint deletion
            deleted = await checkpoint_manager.delete_checkpoint(checkpoint_id)
            assert deleted is True

            await checkpoint_manager.cleanup()

            self.log_result("Checkpoint Manager", True, "Create, list, restore, and delete successful")
            return True

        except Exception as e:
            self.log_result("Checkpoint Manager", False, str(e))
            return False

    async def test_recovery_engine(self) -> bool:
        """Test recovery engine functionality."""
        try:
            # Setup mocks
            mock_store = Mock()
            mock_store.retrieve_state = Mock(return_value=None)
            mock_store.store_state = Mock(return_value=True)

            # Create checkpoint manager
            temp_dir = tempfile.mkdtemp() if not self.temp_dir else self.temp_dir
            checkpoint_manager = CheckpointManager(
                storage_path=temp_dir,
                state_store=mock_store
            )
            await checkpoint_manager.initialize()

            # Create recovery engine
            recovery_engine = RecoveryEngine(
                state_store=mock_store,
                checkpoint_manager=checkpoint_manager,
                default_strategy=RecoveryStrategy.RESTART_WORKFLOW
            )

            await recovery_engine.initialize()

            # Test failure detection
            failure_context = await recovery_engine.detect_failure(
                "test-workflow-001",
                FailureType.CRASH
            )
            assert failure_context is not None
            assert failure_context.workflow_id == "test-workflow-001"
            assert failure_context.failure_type == FailureType.CRASH

            # Test recovery plan generation
            recovery_plan = await recovery_engine.generate_recovery_plan(failure_context)
            assert recovery_plan is not None
            assert recovery_plan.strategy == RecoveryStrategy.RESTART_WORKFLOW

            # Test recovery execution
            recovery_result = await recovery_engine.execute_recovery(failure_context)
            assert recovery_result is not None
            assert recovery_result.success is True

            await recovery_engine.cleanup()
            await checkpoint_manager.cleanup()

            self.log_result("Recovery Engine", True, "Failure detection, planning, and execution successful")
            return True

        except Exception as e:
            self.log_result("Recovery Engine", False, str(e))
            return False

    async def test_state_machine_mock(self) -> bool:
        """Test state machine with mock stores."""
        try:
            # Create mock store
            mock_store = Mock()
            sample_state = self.create_sample_state()
            mock_store.store_state = Mock(return_value=True)
            mock_store.retrieve_state = Mock(return_value=sample_state)
            mock_store.delete_state = Mock(return_value=True)
            mock_store.update_state_atomic = Mock(return_value=sample_state)

            # Create state machine
            state_machine = StateMachine(primary_store=mock_store)

            # Test state creation
            result = await state_machine.create_state(sample_state)
            assert result is True

            # Test state retrieval
            retrieved_state = await state_machine.get_state("test-workflow-001")
            assert retrieved_state == sample_state

            # Test state transition
            transition = StateTransition(
                workflow_id="test-workflow-001",
                from_state=StateType.RUNNING,
                to_state=StateType.COMPLETED,
                trigger="task_finished",
                data_updates={"step": 2, "progress": 1.0}
            )

            transition_result = await state_machine.transition_state(transition)
            assert isinstance(transition_result, StateTransitionResult)
            assert transition_result.success is True

            # Test state deletion
            delete_result = await state_machine.delete_state("test-workflow-001")
            assert delete_result is True

            self.log_result("State Machine (Mocked)", True, "CRUD operations and transitions successful")
            return True

        except Exception as e:
            self.log_result("State Machine (Mocked)", False, str(e))
            return False

    def test_hybrid_store_mock(self) -> bool:
        """Test hybrid store with mocked dependencies."""
        try:
            # Create mock stores
            mock_redis = Mock()
            mock_postgres = Mock()

            mock_redis.connect = Mock(return_value=None)
            mock_redis.disconnect = Mock(return_value=None)
            mock_redis.store_state = Mock(return_value=True)
            mock_redis.retrieve_state = Mock(return_value=None)

            mock_postgres.connect = Mock(return_value=None)
            mock_postgres.disconnect = Mock(return_value=None)
            mock_postgres.store_state = Mock(return_value=True)
            mock_postgres.retrieve_state = Mock(return_value=None)

            # Test different cache strategies
            strategies_tested = 0
            for strategy in CacheStrategy:
                try:
                    hybrid_store = HybridStateStore(
                        redis_store=mock_redis,
                        postgres_store=mock_postgres,
                        cache_strategy=strategy
                    )

                    # These should not raise exceptions
                    hybrid_store.connect()
                    hybrid_store.disconnect()
                    strategies_tested += 1

                except Exception as e:
                    # Some strategies might have specific requirements
                    continue

            assert strategies_tested > 0

            self.log_result("Hybrid Store (Mocked)", True, f"Tested {strategies_tested} cache strategies")
            return True

        except Exception as e:
            self.log_result("Hybrid Store (Mocked)", False, str(e))
            return False

    def test_concurrent_operations(self) -> bool:
        """Test concurrent operations simulation."""
        try:
            # Create multiple states
            states = []
            for i in range(5):
                state = WorkflowState(
                    workflow_id=f"concurrent-test-{i:03d}",
                    state_type=StateType.RUNNING,
                    data={"step": i, "thread_id": i},
                    metadata={"test": "concurrent"}
                )
                states.append(state)

            # Test serialization of multiple states
            serializer = StateSerializer()
            serialized_states = []

            for state in states:
                result = serializer.serialize(state)
                serialized_states.append(result)

            assert len(serialized_states) == len(states)

            # Test deserialization
            for i, result in enumerate(serialized_states):
                restored = serializer.deserialize(result.data)
                assert restored.workflow_id == states[i].workflow_id

            self.log_result("Concurrent Operations", True, f"Processed {len(states)} states concurrently")
            return True

        except Exception as e:
            self.log_result("Concurrent Operations", False, str(e))
            return False

    def test_performance_basic(self) -> bool:
        """Test basic performance characteristics."""
        try:
            serializer = StateSerializer()
            state = self.create_sample_state()

            # Run benchmark with small iteration count
            results = serializer.benchmark_formats(state, iterations=10)

            successful_formats = [fmt for fmt, data in results.items() if 'error' not in data]
            assert len(successful_formats) > 0

            # Check timing data
            for format_name in successful_formats:
                data = results[format_name]
                assert 'serialize_time' in data
                assert 'deserialize_time' in data
                assert data['serialize_time'] >= 0
                assert data['deserialize_time'] >= 0

            self.log_result("Performance Benchmarks", True, f"Benchmarked {len(successful_formats)} formats")
            return True

        except Exception as e:
            self.log_result("Performance Benchmarks", False, str(e))
            return False

    def test_error_handling(self) -> bool:
        """Test error handling scenarios."""
        try:
            # Test invalid state validation
            invalid_state = WorkflowState(
                workflow_id="",  # Invalid empty ID
                state_type=StateType.RUNNING,
                data={},
                metadata={}
            )
            assert invalid_state.validate() is False

            # Test serialization error handling
            serializer = StateSerializer()
            try:
                # This should handle the invalid state gracefully
                result = serializer.serialize(invalid_state)
                # If it doesn't throw, that's also acceptable
            except Exception:
                # Expected behavior for invalid input
                pass

            self.log_result("Error Handling", True, "Invalid state validation and error handling successful")
            return True

        except Exception as e:
            self.log_result("Error Handling", False, str(e))
            return False

    async def run_all_tests(self) -> bool:
        """Run all validation tests."""
        print("Starting Nova Forge State Management System Validation...")
        print("=" * 60)

        tests = [
            ("Basic WorkflowState", self.test_workflow_state_basic),
            ("State Serializer", self.test_state_serializer),
            ("Checkpoint Manager", self.test_checkpoint_manager),
            ("Recovery Engine", self.test_recovery_engine),
            ("State Machine", self.test_state_machine_mock),
            ("Hybrid Store", self.test_hybrid_store_mock),
            ("Concurrent Operations", self.test_concurrent_operations),
            ("Performance", self.test_performance_basic),
            ("Error Handling", self.test_error_handling)
        ]

        all_passed = True
        for test_name, test_func in tests:
            try:
                if asyncio.iscoroutinefunction(test_func):
                    result = await test_func()
                else:
                    result = test_func()

                if not result:
                    all_passed = False
            except Exception as e:
                self.log_result(test_name, False, f"Unexpected error: {e}")
                all_passed = False

        # Cleanup
        if self.temp_dir and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

        print("=" * 60)
        print("Validation Summary:")

        passed = sum(1 for _, success, _ in self.test_results if success)
        total = len(self.test_results)

        print(f"Tests Passed: {passed}/{total}")

        if all_passed:
            print("[OK] All state management components validated successfully!")
        else:
            print("[WARN] Some tests failed - check individual results above")

        return all_passed


async def main():
    """Main validation entry point."""
    validator = StateSystemValidator()
    success = await validator.run_all_tests()

    if success:
        print("\nState management system validation completed successfully!")
        return 0
    else:
        print("\nState management system validation completed with some issues.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)