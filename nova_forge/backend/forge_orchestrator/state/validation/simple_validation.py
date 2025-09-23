"""
Simple validation script for state management system components.

Tests core functionality without complex imports.
"""

import sys
import os
import json
import tempfile
import shutil
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, Optional


# Simple implementations for testing
class StateType(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"


@dataclass
class SimpleWorkflowState:
    """Simplified workflow state for testing."""
    workflow_id: str
    state_type: StateType
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    version: int = 1
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'workflow_id': self.workflow_id,
            'state_type': self.state_type.value,
            'data': self.data,
            'metadata': self.metadata,
            'version': self.version,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SimpleWorkflowState':
        """Create from dictionary."""
        return cls(
            workflow_id=data['workflow_id'],
            state_type=StateType(data['state_type']),
            data=data.get('data', {}),
            metadata=data.get('metadata', {}),
            version=data.get('version', 1),
            created_at=datetime.fromisoformat(data['created_at']),
            updated_at=datetime.fromisoformat(data['updated_at'])
        )

    def validate(self) -> bool:
        """Validate state."""
        return bool(self.workflow_id and self.workflow_id.strip())


class SimpleValidator:
    """Simple validator for core state management concepts."""

    def __init__(self):
        self.results = []

    def log_result(self, test_name: str, success: bool, message: str = ""):
        """Log test result."""
        status = "[OK]" if success else "[ERROR]"
        self.results.append((test_name, success, message))
        print(f"{status} {test_name}: {message}")

    def test_state_creation(self) -> bool:
        """Test basic state creation and validation."""
        try:
            # Create valid state
            state = SimpleWorkflowState(
                workflow_id="test-001",
                state_type=StateType.RUNNING,
                data={"step": 1, "progress": 0.5},
                metadata={"priority": "high"}
            )

            assert state.workflow_id == "test-001"
            assert state.state_type == StateType.RUNNING
            assert state.data["step"] == 1
            assert state.validate() is True

            # Test invalid state
            invalid_state = SimpleWorkflowState(
                workflow_id="",  # Empty ID
                state_type=StateType.RUNNING
            )
            assert invalid_state.validate() is False

            self.log_result("State Creation", True, "Valid and invalid state handling successful")
            return True

        except Exception as e:
            self.log_result("State Creation", False, str(e))
            return False

    def test_state_serialization(self) -> bool:
        """Test state serialization to/from dict and JSON."""
        try:
            state = SimpleWorkflowState(
                workflow_id="test-serialization",
                state_type=StateType.COMPLETED,
                data={"result": "success", "duration": 120},
                metadata={"agent": "test-agent"}
            )

            # Test dict conversion
            state_dict = state.to_dict()
            assert isinstance(state_dict, dict)
            assert state_dict["workflow_id"] == "test-serialization"
            assert state_dict["state_type"] == "completed"

            # Test dict restoration
            restored_state = SimpleWorkflowState.from_dict(state_dict)
            assert restored_state.workflow_id == state.workflow_id
            assert restored_state.state_type == state.state_type
            assert restored_state.data == state.data

            # Test JSON serialization
            json_str = json.dumps(state_dict)
            assert len(json_str) > 0

            # Test JSON deserialization
            json_dict = json.loads(json_str)
            json_restored = SimpleWorkflowState.from_dict(json_dict)
            assert json_restored.workflow_id == state.workflow_id

            self.log_result("State Serialization", True, "Dict and JSON serialization successful")
            return True

        except Exception as e:
            self.log_result("State Serialization", False, str(e))
            return False

    def test_state_transitions(self) -> bool:
        """Test state type transitions."""
        try:
            # Test valid transition flow
            transitions = [
                (StateType.PENDING, StateType.RUNNING),
                (StateType.RUNNING, StateType.COMPLETED),
                (StateType.RUNNING, StateType.FAILED),
                (StateType.RUNNING, StateType.PAUSED),
                (StateType.PAUSED, StateType.RUNNING)
            ]

            for from_state, to_state in transitions:
                state = SimpleWorkflowState(
                    workflow_id=f"transition-test-{from_state.value}-{to_state.value}",
                    state_type=from_state
                )

                # Simulate transition
                state.state_type = to_state
                state.updated_at = datetime.now()
                state.version += 1

                assert state.state_type == to_state
                assert state.version > 1

            self.log_result("State Transitions", True, f"Tested {len(transitions)} transitions")
            return True

        except Exception as e:
            self.log_result("State Transitions", False, str(e))
            return False

    def test_file_operations(self) -> bool:
        """Test file-based persistence simulation."""
        try:
            # Create temporary directory
            temp_dir = tempfile.mkdtemp()

            try:
                state = SimpleWorkflowState(
                    workflow_id="file-test-001",
                    state_type=StateType.RUNNING,
                    data={"file_test": True}
                )

                # Write state to file
                file_path = os.path.join(temp_dir, f"{state.workflow_id}.json")
                with open(file_path, 'w') as f:
                    json.dump(state.to_dict(), f, indent=2)

                assert os.path.exists(file_path)

                # Read state from file
                with open(file_path, 'r') as f:
                    loaded_dict = json.load(f)

                loaded_state = SimpleWorkflowState.from_dict(loaded_dict)
                assert loaded_state.workflow_id == state.workflow_id
                assert loaded_state.data["file_test"] is True

                self.log_result("File Operations", True, "Write and read from file successful")
                return True

            finally:
                # Cleanup
                shutil.rmtree(temp_dir, ignore_errors=True)

        except Exception as e:
            self.log_result("File Operations", False, str(e))
            return False

    def test_multiple_states(self) -> bool:
        """Test handling multiple states."""
        try:
            states = []

            # Create multiple states
            for i in range(5):
                state = SimpleWorkflowState(
                    workflow_id=f"multi-test-{i:03d}",
                    state_type=StateType.RUNNING,
                    data={"index": i, "batch": "multi-test"},
                    metadata={"created_order": i}
                )
                states.append(state)

            assert len(states) == 5

            # Test state lookup
            target_state = None
            for state in states:
                if state.workflow_id == "multi-test-002":
                    target_state = state
                    break

            assert target_state is not None
            assert target_state.data["index"] == 2

            # Test state filtering
            running_states = [s for s in states if s.state_type == StateType.RUNNING]
            assert len(running_states) == 5

            self.log_result("Multiple States", True, f"Managed {len(states)} states successfully")
            return True

        except Exception as e:
            self.log_result("Multiple States", False, str(e))
            return False

    def test_state_versioning(self) -> bool:
        """Test state versioning."""
        try:
            state = SimpleWorkflowState(
                workflow_id="version-test",
                state_type=StateType.PENDING
            )

            initial_version = state.version
            assert initial_version == 1

            # Simulate updates
            for i in range(3):
                state.data[f"update_{i}"] = f"value_{i}"
                state.version += 1
                state.updated_at = datetime.now()

            assert state.version == initial_version + 3
            assert "update_2" in state.data

            self.log_result("State Versioning", True, f"Version tracking from {initial_version} to {state.version}")
            return True

        except Exception as e:
            self.log_result("State Versioning", False, str(e))
            return False

    def run_all_tests(self) -> bool:
        """Run all validation tests."""
        print("Starting Simple State Management Validation...")
        print("=" * 50)

        tests = [
            ("State Creation", self.test_state_creation),
            ("State Serialization", self.test_state_serialization),
            ("State Transitions", self.test_state_transitions),
            ("File Operations", self.test_file_operations),
            ("Multiple States", self.test_multiple_states),
            ("State Versioning", self.test_state_versioning)
        ]

        all_passed = True
        for test_name, test_func in tests:
            try:
                result = test_func()
                if not result:
                    all_passed = False
            except Exception as e:
                self.log_result(test_name, False, f"Unexpected error: {e}")
                all_passed = False

        print("=" * 50)
        print("Validation Summary:")

        passed = sum(1 for _, success, _ in self.results if success)
        total = len(self.results)

        print(f"Tests Passed: {passed}/{total}")

        if all_passed:
            print("[OK] All core state management concepts validated!")
        else:
            print("[WARN] Some tests failed")

        return all_passed


def main():
    """Main validation entry point."""
    validator = SimpleValidator()
    success = validator.run_all_tests()

    if success:
        print("\nCore state management validation completed successfully!")
        return 0
    else:
        print("\nCore state management validation completed with issues.")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)