"""
State Machine for Saga Pattern
Manages saga state transitions and persistence
"""

import asyncio
import logging
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Set, Callable, Tuple
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import json


logger = logging.getLogger(__name__)


class SagaState(str, Enum):
    """Saga state definitions"""
    CREATED = "created"
    INITIALIZED = "initialized"
    EXECUTING = "executing"
    SUSPENDED = "suspended"
    COMPENSATING = "compensating"
    COMPLETED = "completed"
    FAILED = "failed"
    COMPENSATED = "compensated"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class TransitionType(str, Enum):
    """Types of state transitions"""
    START = "start"
    STEP_COMPLETE = "step_complete"
    STEP_FAILED = "step_failed"
    SUSPEND = "suspend"
    RESUME = "resume"
    COMPENSATE = "compensate"
    CANCEL = "cancel"
    TIMEOUT = "timeout"
    COMPLETE = "complete"


@dataclass
class StateTransition:
    """Represents a state transition"""
    from_state: SagaState
    to_state: SagaState
    transition_type: Optional[TransitionType] = None
    step_name: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def is_valid(self) -> bool:
        """Check if transition is valid"""
        return self.from_state != self.to_state


@dataclass
class TransitionResult:
    """Result of a state transition"""
    success: bool
    previous_state: SagaState
    current_state: SagaState
    transition: StateTransition
    error: Optional[str] = None

    @property
    def failed(self) -> bool:
        return not self.success


@dataclass
class StateSnapshot:
    """Snapshot of saga state at a point in time"""
    saga_id: str
    state: SagaState
    step_states: Dict[str, str]
    completed_steps: List[str]
    failed_steps: List[str]
    variables: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    version: int = 1

    def to_json(self) -> str:
        """Serialize to JSON"""
        return json.dumps({
            'saga_id': self.saga_id,
            'state': self.state.value,
            'step_states': self.step_states,
            'completed_steps': self.completed_steps,
            'failed_steps': self.failed_steps,
            'variables': self.variables,
            'timestamp': self.timestamp.isoformat(),
            'version': self.version
        })

    @staticmethod
    def from_json(data: str) -> 'StateSnapshot':
        """Deserialize from JSON"""
        obj = json.loads(data)
        return StateSnapshot(
            saga_id=obj['saga_id'],
            state=SagaState(obj['state']),
            step_states=obj['step_states'],
            completed_steps=obj['completed_steps'],
            failed_steps=obj['failed_steps'],
            variables=obj['variables'],
            timestamp=datetime.fromisoformat(obj['timestamp']),
            version=obj.get('version', 1)
        )


class StateTransitionRule:
    """Rule for valid state transitions"""

    def __init__(
        self,
        from_states: Set[SagaState],
        to_state: SagaState,
        condition: Optional[Callable[[StateTransition], bool]] = None
    ):
        self.from_states = from_states
        self.to_state = to_state
        self.condition = condition

    def is_valid(self, transition: StateTransition) -> bool:
        """Check if transition matches this rule"""
        if transition.from_state not in self.from_states:
            return False

        if transition.to_state != self.to_state:
            return False

        if self.condition and not self.condition(transition):
            return False

        return True


class SagaStateMachine:
    """State machine for managing saga execution state"""

    # Valid state transitions
    TRANSITION_RULES = [
        # Starting transitions
        StateTransitionRule(
            {SagaState.CREATED},
            SagaState.INITIALIZED
        ),
        StateTransitionRule(
            {SagaState.INITIALIZED},
            SagaState.EXECUTING
        ),

        # Execution transitions
        StateTransitionRule(
            {SagaState.EXECUTING},
            SagaState.EXECUTING  # Step completed, still executing
        ),
        StateTransitionRule(
            {SagaState.EXECUTING},
            SagaState.COMPLETED
        ),
        StateTransitionRule(
            {SagaState.EXECUTING},
            SagaState.FAILED
        ),
        StateTransitionRule(
            {SagaState.EXECUTING},
            SagaState.SUSPENDED
        ),

        # Suspension/Resume
        StateTransitionRule(
            {SagaState.SUSPENDED},
            SagaState.EXECUTING
        ),
        StateTransitionRule(
            {SagaState.SUSPENDED},
            SagaState.CANCELLED
        ),

        # Compensation transitions
        StateTransitionRule(
            {SagaState.FAILED},
            SagaState.COMPENSATING
        ),
        StateTransitionRule(
            {SagaState.CANCELLED},
            SagaState.COMPENSATING
        ),
        StateTransitionRule(
            {SagaState.COMPENSATING},
            SagaState.COMPENSATED
        ),
        StateTransitionRule(
            {SagaState.COMPENSATING},
            SagaState.FAILED
        ),

        # Timeout
        StateTransitionRule(
            {SagaState.EXECUTING, SagaState.SUSPENDED},
            SagaState.TIMEOUT
        ),
        StateTransitionRule(
            {SagaState.TIMEOUT},
            SagaState.COMPENSATING
        ),
    ]

    def __init__(self):
        self.saga_states: Dict[str, SagaState] = {}
        self.transition_history: Dict[str, List[StateTransition]] = {}
        self.state_snapshots: Dict[str, List[StateSnapshot]] = {}
        self.hooks: Dict[str, List[Callable]] = {
            'before_transition': [],
            'after_transition': [],
            'on_state_enter': {},
            'on_state_exit': {}
        }
        self.custom_rules: List[StateTransitionRule] = []

    def add_custom_rule(self, rule: StateTransitionRule) -> None:
        """Add a custom transition rule"""
        self.custom_rules.append(rule)

    def add_hook(
        self,
        hook_type: str,
        hook: Callable,
        state: Optional[SagaState] = None
    ) -> None:
        """Add a lifecycle hook"""
        if hook_type in ['on_state_enter', 'on_state_exit']:
            if state:
                if state.value not in self.hooks[hook_type]:
                    self.hooks[hook_type][state.value] = []
                self.hooks[hook_type][state.value].append(hook)
        else:
            self.hooks[hook_type].append(hook)

    async def initialize(self, saga_id: str) -> SagaState:
        """Initialize a new saga state"""
        initial_state = SagaState.CREATED
        self.saga_states[saga_id] = initial_state
        self.transition_history[saga_id] = []
        self.state_snapshots[saga_id] = []

        # Create initial snapshot
        snapshot = StateSnapshot(
            saga_id=saga_id,
            state=initial_state,
            step_states={},
            completed_steps=[],
            failed_steps=[],
            variables={}
        )
        self.state_snapshots[saga_id].append(snapshot)

        logger.info(f"Initialized saga {saga_id} with state {initial_state}")
        return initial_state

    async def transition(
        self,
        saga_id: str,
        transition: StateTransition
    ) -> TransitionResult:
        """Execute a state transition"""
        if saga_id not in self.saga_states:
            await self.initialize(saga_id)

        current_state = self.saga_states[saga_id]
        transition.from_state = current_state

        # Validate transition
        if not self._is_valid_transition(transition):
            error = f"Invalid transition from {current_state} to {transition.to_state}"
            logger.error(error)
            return TransitionResult(
                success=False,
                previous_state=current_state,
                current_state=current_state,
                transition=transition,
                error=error
            )

        try:
            # Run before transition hooks
            await self._run_hooks('before_transition', saga_id, transition)

            # Run exit hooks for current state
            await self._run_state_hooks('on_state_exit', current_state, saga_id, transition)

            # Update state
            self.saga_states[saga_id] = transition.to_state

            # Record transition
            self.transition_history[saga_id].append(transition)

            # Run enter hooks for new state
            await self._run_state_hooks('on_state_enter', transition.to_state, saga_id, transition)

            # Run after transition hooks
            await self._run_hooks('after_transition', saga_id, transition)

            # Create snapshot
            await self._create_snapshot(saga_id, transition)

            logger.info(
                f"Saga {saga_id} transitioned from {current_state} to {transition.to_state}"
            )

            return TransitionResult(
                success=True,
                previous_state=current_state,
                current_state=transition.to_state,
                transition=transition
            )

        except Exception as e:
            logger.error(f"Transition failed for saga {saga_id}: {e}")

            # Rollback state on error
            self.saga_states[saga_id] = current_state

            return TransitionResult(
                success=False,
                previous_state=current_state,
                current_state=current_state,
                transition=transition,
                error=str(e)
            )

    def get_state(self, saga_id: str) -> Optional[SagaState]:
        """Get current state of a saga"""
        return self.saga_states.get(saga_id)

    def get_history(self, saga_id: str) -> List[StateTransition]:
        """Get transition history for a saga"""
        return self.transition_history.get(saga_id, [])

    def get_snapshots(self, saga_id: str) -> List[StateSnapshot]:
        """Get state snapshots for a saga"""
        return self.state_snapshots.get(saga_id, [])

    def get_latest_snapshot(self, saga_id: str) -> Optional[StateSnapshot]:
        """Get the latest snapshot for a saga"""
        snapshots = self.state_snapshots.get(saga_id, [])
        return snapshots[-1] if snapshots else None

    async def restore_from_snapshot(self, snapshot: StateSnapshot) -> bool:
        """Restore saga state from a snapshot"""
        try:
            saga_id = snapshot.saga_id
            self.saga_states[saga_id] = snapshot.state

            # Clear and rebuild history up to snapshot
            if saga_id not in self.state_snapshots:
                self.state_snapshots[saga_id] = []
            self.state_snapshots[saga_id].append(snapshot)

            logger.info(f"Restored saga {saga_id} from snapshot at {snapshot.timestamp}")
            return True

        except Exception as e:
            logger.error(f"Failed to restore from snapshot: {e}")
            return False

    def can_transition(
        self,
        saga_id: str,
        to_state: SagaState
    ) -> bool:
        """Check if a transition to the given state is valid"""
        current_state = self.saga_states.get(saga_id)
        if not current_state:
            return False

        transition = StateTransition(
            from_state=current_state,
            to_state=to_state
        )

        return self._is_valid_transition(transition)

    def get_available_transitions(self, saga_id: str) -> List[SagaState]:
        """Get list of valid states that can be transitioned to"""
        current_state = self.saga_states.get(saga_id)
        if not current_state:
            return []

        available = []
        all_rules = self.TRANSITION_RULES + self.custom_rules

        for rule in all_rules:
            if current_state in rule.from_states:
                available.append(rule.to_state)

        return list(set(available))

    def is_terminal_state(self, state: SagaState) -> bool:
        """Check if a state is terminal (no outgoing transitions)"""
        terminal_states = {
            SagaState.COMPLETED,
            SagaState.COMPENSATED,
            SagaState.FAILED  # Failed without compensation
        }
        return state in terminal_states

    def _is_valid_transition(self, transition: StateTransition) -> bool:
        """Check if a transition is valid"""
        all_rules = self.TRANSITION_RULES + self.custom_rules

        for rule in all_rules:
            if rule.is_valid(transition):
                return True

        return False

    async def _create_snapshot(
        self,
        saga_id: str,
        transition: StateTransition
    ) -> None:
        """Create a state snapshot"""
        latest = self.get_latest_snapshot(saga_id)

        snapshot = StateSnapshot(
            saga_id=saga_id,
            state=transition.to_state,
            step_states=latest.step_states if latest else {},
            completed_steps=latest.completed_steps if latest else [],
            failed_steps=latest.failed_steps if latest else [],
            variables=latest.variables if latest else {},
            version=(latest.version + 1) if latest else 1
        )

        # Update based on transition
        if transition.step_name:
            if transition.transition_type == TransitionType.STEP_COMPLETE:
                snapshot.completed_steps.append(transition.step_name)
                snapshot.step_states[transition.step_name] = "completed"
            elif transition.transition_type == TransitionType.STEP_FAILED:
                snapshot.failed_steps.append(transition.step_name)
                snapshot.step_states[transition.step_name] = "failed"

        self.state_snapshots[saga_id].append(snapshot)

    async def _run_hooks(
        self,
        hook_type: str,
        saga_id: str,
        transition: StateTransition
    ) -> None:
        """Run lifecycle hooks"""
        for hook in self.hooks.get(hook_type, []):
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(saga_id, transition)
                else:
                    hook(saga_id, transition)
            except Exception as e:
                logger.error(f"Hook {hook_type} failed: {e}")

    async def _run_state_hooks(
        self,
        hook_type: str,
        state: SagaState,
        saga_id: str,
        transition: StateTransition
    ) -> None:
        """Run state-specific hooks"""
        state_hooks = self.hooks.get(hook_type, {})
        for hook in state_hooks.get(state.value, []):
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(saga_id, transition)
                else:
                    hook(saga_id, transition)
            except Exception as e:
                logger.error(f"State hook {hook_type} for {state} failed: {e}")


class StateMachineVisualizer:
    """Utility to visualize state machine transitions"""

    @staticmethod
    def generate_mermaid_diagram(
        state_machine: SagaStateMachine,
        saga_id: Optional[str] = None
    ) -> str:
        """Generate Mermaid diagram for state transitions"""
        lines = ["stateDiagram-v2"]

        # Add states
        for state in SagaState:
            if state_machine.is_terminal_state(state):
                lines.append(f"    {state.value} : {state.value} [Terminal]")
            else:
                lines.append(f"    {state.value} : {state.value}")

        # Add transitions
        all_rules = state_machine.TRANSITION_RULES + state_machine.custom_rules
        for rule in all_rules:
            for from_state in rule.from_states:
                lines.append(f"    {from_state.value} --> {rule.to_state.value}")

        # If saga_id provided, highlight current state
        if saga_id:
            current = state_machine.get_state(saga_id)
            if current:
                lines.append(f"    classDef current fill:#f9f,stroke:#333,stroke-width:4px")
                lines.append(f"    class {current.value} current")

        return "\n".join(lines)

    @staticmethod
    def generate_history_timeline(
        state_machine: SagaStateMachine,
        saga_id: str
    ) -> str:
        """Generate timeline of state transitions"""
        history = state_machine.get_history(saga_id)

        lines = ["Timeline of State Transitions"]
        lines.append("=" * 50)

        for transition in history:
            lines.append(
                f"{transition.timestamp.isoformat()}: "
                f"{transition.from_state.value} → {transition.to_state.value}"
            )

            if transition.step_name:
                lines.append(f"  Step: {transition.step_name}")

            if transition.error:
                lines.append(f"  Error: {transition.error}")

        return "\n".join(lines)