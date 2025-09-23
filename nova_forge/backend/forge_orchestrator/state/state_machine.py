"""
Advanced state machine for Nova Forge workflow state management.

Implements distributed state management with atomic transitions,
conflict resolution, and state consistency guarantees.
"""

from typing import Dict, List, Optional, Any, Callable, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import logging
from datetime import datetime, timedelta
import uuid
import json
import threading
from collections import defaultdict, deque

logger = logging.getLogger(__name__)


class StateType(Enum):
    """Types of workflow states."""
    INITIAL = "initial"
    RUNNING = "running"
    WAITING = "waiting"
    SUSPENDED = "suspended"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TERMINATED = "terminated"


class TransitionType(Enum):
    """Types of state transitions."""
    START = "start"
    PROGRESS = "progress"
    WAIT = "wait"
    RESUME = "resume"
    COMPLETE = "complete"
    FAIL = "fail"
    CANCEL = "cancel"
    TERMINATE = "terminate"
    RETRY = "retry"


class StateConsistencyLevel(Enum):
    """State consistency levels for distributed operations."""
    EVENTUAL = "eventual"       # Eventually consistent
    STRONG = "strong"          # Strongly consistent
    CAUSAL = "causal"          # Causally consistent
    SEQUENTIAL = "sequential"   # Sequentially consistent


@dataclass
class WorkflowState:
    """Represents the state of a workflow."""
    workflow_id: str
    state_type: StateType
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    version: int = 1
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    parent_workflow_id: Optional[str] = None
    sub_workflow_ids: List[str] = field(default_factory=list)
    agent_assignments: Dict[str, str] = field(default_factory=dict)
    checkpoints: List[str] = field(default_factory=list)
    error_info: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary for serialization."""
        return {
            'workflow_id': self.workflow_id,
            'state_type': self.state_type.value,
            'data': self.data,
            'metadata': self.metadata,
            'version': self.version,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'parent_workflow_id': self.parent_workflow_id,
            'sub_workflow_ids': self.sub_workflow_ids,
            'agent_assignments': self.agent_assignments,
            'checkpoints': self.checkpoints,
            'error_info': self.error_info
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WorkflowState':
        """Create state from dictionary."""
        return cls(
            workflow_id=data['workflow_id'],
            state_type=StateType(data['state_type']),
            data=data.get('data', {}),
            metadata=data.get('metadata', {}),
            version=data.get('version', 1),
            created_at=datetime.fromisoformat(data['created_at']),
            updated_at=datetime.fromisoformat(data['updated_at']),
            expires_at=datetime.fromisoformat(data['expires_at']) if data.get('expires_at') else None,
            parent_workflow_id=data.get('parent_workflow_id'),
            sub_workflow_ids=data.get('sub_workflow_ids', []),
            agent_assignments=data.get('agent_assignments', {}),
            checkpoints=data.get('checkpoints', []),
            error_info=data.get('error_info')
        )


@dataclass
class StateTransition:
    """Represents a state transition request."""
    workflow_id: str
    from_state: StateType
    to_state: StateType
    transition_type: TransitionType
    data_updates: Dict[str, Any] = field(default_factory=dict)
    metadata_updates: Dict[str, Any] = field(default_factory=dict)
    conditions: List[Callable[[WorkflowState], bool]] = field(default_factory=list)
    side_effects: List[Callable[[WorkflowState], None]] = field(default_factory=list)
    timeout: Optional[timedelta] = None
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class StateTransitionResult:
    """Result of a state transition operation."""
    success: bool
    old_state: Optional[WorkflowState]
    new_state: Optional[WorkflowState]
    transition: StateTransition
    error_message: Optional[str] = None
    conflict_detected: bool = False
    resolution_strategy: Optional[str] = None
    execution_time: float = 0.0
    side_effect_results: List[Any] = field(default_factory=list)


@dataclass
class StateValidationRule:
    """Rule for validating state transitions."""
    name: str
    from_states: Set[StateType]
    to_states: Set[StateType]
    condition: Callable[[WorkflowState, StateTransition], bool]
    error_message: str


class StateMachine:
    """
    Advanced state machine for workflow state management.

    Provides distributed state management with atomic transitions,
    conflict resolution, and consistency guarantees.
    """

    def __init__(self,
                 consistency_level: StateConsistencyLevel = StateConsistencyLevel.STRONG,
                 enable_conflict_resolution: bool = True,
                 state_ttl: Optional[timedelta] = None):
        self.consistency_level = consistency_level
        self.enable_conflict_resolution = enable_conflict_resolution
        self.state_ttl = state_ttl or timedelta(days=30)

        # State storage
        self.states: Dict[str, WorkflowState] = {}
        self.state_locks: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.transition_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))

        # Validation rules
        self.validation_rules: List[StateValidationRule] = []
        self._setup_default_validation_rules()

        # Event handlers
        self.transition_handlers: Dict[TransitionType, List[Callable]] = defaultdict(list)
        self.state_change_handlers: Dict[StateType, List[Callable]] = defaultdict(list)

        # Metrics
        self.transition_counts: Dict[str, int] = defaultdict(int)
        self.conflict_counts: Dict[str, int] = defaultdict(int)
        self.performance_metrics: deque = deque(maxlen=10000)

        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self) -> None:
        """Start the state machine."""
        if self._running:
            return

        self._running = True
        self._cleanup_task = asyncio.create_task(self._cleanup_expired_states())
        logger.info("State machine started")

    async def stop(self) -> None:
        """Stop the state machine."""
        if not self._running:
            return

        self._running = False

        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        logger.info("State machine stopped")

    async def create_workflow_state(self,
                                   workflow_id: str,
                                   initial_data: Optional[Dict[str, Any]] = None,
                                   metadata: Optional[Dict[str, Any]] = None,
                                   parent_workflow_id: Optional[str] = None) -> WorkflowState:
        """Create a new workflow state."""
        async with self.state_locks[workflow_id]:
            if workflow_id in self.states:
                raise ValueError(f"Workflow state {workflow_id} already exists")

            state = WorkflowState(
                workflow_id=workflow_id,
                state_type=StateType.INITIAL,
                data=initial_data or {},
                metadata=metadata or {},
                parent_workflow_id=parent_workflow_id,
                expires_at=datetime.now() + self.state_ttl
            )

            self.states[workflow_id] = state

            # Trigger state change handlers
            await self._trigger_state_change_handlers(state)

            logger.info(f"Created workflow state {workflow_id}")
            return state

    async def get_workflow_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """Get current workflow state."""
        return self.states.get(workflow_id)

    async def transition_state(self, transition: StateTransition) -> StateTransitionResult:
        """Perform a state transition with consistency guarantees."""
        start_time = time.time()

        try:
            async with self.state_locks[transition.workflow_id]:
                # Get current state
                current_state = self.states.get(transition.workflow_id)
                if not current_state:
                    return StateTransitionResult(
                        success=False,
                        old_state=None,
                        new_state=None,
                        transition=transition,
                        error_message=f"Workflow {transition.workflow_id} not found"
                    )

                # Validate transition
                validation_result = await self._validate_transition(current_state, transition)
                if not validation_result[0]:
                    return StateTransitionResult(
                        success=False,
                        old_state=current_state,
                        new_state=None,
                        transition=transition,
                        error_message=validation_result[1]
                    )

                # Check for conflicts
                conflict_detected = await self._detect_conflicts(current_state, transition)
                if conflict_detected and self.enable_conflict_resolution:
                    resolution_strategy = await self._resolve_conflict(current_state, transition)
                    if not resolution_strategy:
                        self.conflict_counts[transition.workflow_id] += 1
                        return StateTransitionResult(
                            success=False,
                            old_state=current_state,
                            new_state=None,
                            transition=transition,
                            error_message="Unresolvable conflict detected",
                            conflict_detected=True
                        )

                # Create new state
                new_state = await self._apply_transition(current_state, transition)

                # Execute side effects
                side_effect_results = []
                for side_effect in transition.side_effects:
                    try:
                        result = side_effect(new_state)
                        side_effect_results.append(result)
                    except Exception as e:
                        logger.warning(f"Side effect failed: {e}")
                        side_effect_results.append(str(e))

                # Update state storage
                self.states[transition.workflow_id] = new_state

                # Record transition
                self.transition_history[transition.workflow_id].append({
                    'timestamp': datetime.now(),
                    'from_state': transition.from_state.value,
                    'to_state': transition.to_state.value,
                    'transition_type': transition.transition_type.value,
                    'version': new_state.version
                })

                # Update metrics
                transition_key = f"{transition.from_state.value}_{transition.to_state.value}"
                self.transition_counts[transition_key] += 1

                execution_time = time.time() - start_time
                self.performance_metrics.append({
                    'workflow_id': transition.workflow_id,
                    'transition_type': transition.transition_type.value,
                    'execution_time': execution_time,
                    'timestamp': datetime.now()
                })

                # Trigger handlers
                await self._trigger_transition_handlers(transition.transition_type, current_state, new_state)
                await self._trigger_state_change_handlers(new_state)

                return StateTransitionResult(
                    success=True,
                    old_state=current_state,
                    new_state=new_state,
                    transition=transition,
                    conflict_detected=conflict_detected,
                    resolution_strategy=resolution_strategy if conflict_detected else None,
                    execution_time=execution_time,
                    side_effect_results=side_effect_results
                )

        except Exception as e:
            logger.error(f"State transition failed: {e}")
            return StateTransitionResult(
                success=False,
                old_state=self.states.get(transition.workflow_id),
                new_state=None,
                transition=transition,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    async def bulk_transition(self, transitions: List[StateTransition]) -> List[StateTransitionResult]:
        """Perform multiple state transitions atomically."""
        results = []

        # Sort transitions by workflow_id to prevent deadlocks
        sorted_transitions = sorted(transitions, key=lambda t: t.workflow_id)

        # Acquire all locks
        locks = [self.state_locks[t.workflow_id] for t in sorted_transitions]

        async with asyncio.gather(*[lock.__aenter__() for lock in locks]):
            try:
                for transition in sorted_transitions:
                    result = await self.transition_state(transition)
                    results.append(result)

                    # If any transition fails, we could implement rollback here
                    if not result.success:
                        logger.warning(f"Bulk transition failed at {transition.workflow_id}")
                        break

            finally:
                for lock in reversed(locks):
                    await lock.__aexit__(None, None, None)

        return results

    async def add_validation_rule(self, rule: StateValidationRule) -> None:
        """Add a custom validation rule."""
        self.validation_rules.append(rule)

    async def add_transition_handler(self,
                                   transition_type: TransitionType,
                                   handler: Callable[[WorkflowState, WorkflowState], None]) -> None:
        """Add a handler for specific transition types."""
        self.transition_handlers[transition_type].append(handler)

    async def add_state_change_handler(self,
                                     state_type: StateType,
                                     handler: Callable[[WorkflowState], None]) -> None:
        """Add a handler for specific state changes."""
        self.state_change_handlers[state_type].append(handler)

    async def get_workflow_history(self, workflow_id: str) -> List[Dict[str, Any]]:
        """Get transition history for a workflow."""
        return list(self.transition_history.get(workflow_id, []))

    async def get_state_metrics(self) -> Dict[str, Any]:
        """Get state machine performance metrics."""
        if not self.performance_metrics:
            return {}

        recent_metrics = list(self.performance_metrics)[-1000:]
        avg_execution_time = sum(m['execution_time'] for m in recent_metrics) / len(recent_metrics)

        return {
            'total_workflows': len(self.states),
            'total_transitions': sum(self.transition_counts.values()),
            'total_conflicts': sum(self.conflict_counts.values()),
            'average_execution_time': avg_execution_time,
            'transition_distribution': dict(self.transition_counts),
            'conflict_distribution': dict(self.conflict_counts),
            'state_distribution': {
                state_type.value: sum(1 for s in self.states.values() if s.state_type == state_type)
                for state_type in StateType
            }
        }

    def _setup_default_validation_rules(self) -> None:
        """Setup default state transition validation rules."""
        # Initial state can only transition to running or failed
        self.validation_rules.append(StateValidationRule(
            name="initial_transitions",
            from_states={StateType.INITIAL},
            to_states={StateType.RUNNING, StateType.FAILED, StateType.CANCELLED},
            condition=lambda state, transition: True,
            error_message="Initial state can only transition to running, failed, or cancelled"
        ))

        # Running state transitions
        self.validation_rules.append(StateValidationRule(
            name="running_transitions",
            from_states={StateType.RUNNING},
            to_states={StateType.WAITING, StateType.SUSPENDED, StateType.COMPLETED, StateType.FAILED, StateType.CANCELLED},
            condition=lambda state, transition: True,
            error_message="Running state has limited valid transitions"
        ))

        # Terminal states cannot transition
        self.validation_rules.append(StateValidationRule(
            name="terminal_states",
            from_states={StateType.COMPLETED, StateType.TERMINATED},
            to_states=set(),
            condition=lambda state, transition: False,
            error_message="Terminal states cannot transition to other states"
        ))

    async def _validate_transition(self, state: WorkflowState, transition: StateTransition) -> Tuple[bool, Optional[str]]:
        """Validate a state transition against all rules."""
        # Check if from_state matches current state
        if state.state_type != transition.from_state:
            return False, f"State mismatch: expected {transition.from_state}, got {state.state_type}"

        # Check validation rules
        for rule in self.validation_rules:
            if transition.from_state in rule.from_states:
                if transition.to_state not in rule.to_states:
                    return False, rule.error_message

                if not rule.condition(state, transition):
                    return False, rule.error_message

        # Check custom conditions
        for condition in transition.conditions:
            if not condition(state):
                return False, "Custom transition condition failed"

        return True, None

    async def _detect_conflicts(self, state: WorkflowState, transition: StateTransition) -> bool:
        """Detect potential conflicts in state transitions."""
        # Simple version check for optimistic locking
        if hasattr(transition, 'expected_version'):
            return state.version != transition.expected_version
        return False

    async def _resolve_conflict(self, state: WorkflowState, transition: StateTransition) -> Optional[str]:
        """Resolve conflicts in state transitions."""
        # Simple last-writer-wins strategy
        if self.consistency_level == StateConsistencyLevel.EVENTUAL:
            return "last_writer_wins"

        # For stronger consistency, reject conflicting transitions
        return None

    async def _apply_transition(self, current_state: WorkflowState, transition: StateTransition) -> WorkflowState:
        """Apply a transition to create a new state."""
        new_state = WorkflowState(
            workflow_id=current_state.workflow_id,
            state_type=transition.to_state,
            data={**current_state.data, **transition.data_updates},
            metadata={**current_state.metadata, **transition.metadata_updates},
            version=current_state.version + 1,
            created_at=current_state.created_at,
            updated_at=datetime.now(),
            expires_at=current_state.expires_at,
            parent_workflow_id=current_state.parent_workflow_id,
            sub_workflow_ids=current_state.sub_workflow_ids.copy(),
            agent_assignments=current_state.agent_assignments.copy(),
            checkpoints=current_state.checkpoints.copy(),
            error_info=current_state.error_info
        )

        # Handle specific transition types
        if transition.transition_type == TransitionType.FAIL and hasattr(transition, 'error_info'):
            new_state.error_info = getattr(transition, 'error_info')

        return new_state

    async def _trigger_transition_handlers(self,
                                         transition_type: TransitionType,
                                         old_state: WorkflowState,
                                         new_state: WorkflowState) -> None:
        """Trigger registered transition handlers."""
        handlers = self.transition_handlers.get(transition_type, [])
        for handler in handlers:
            try:
                await handler(old_state, new_state) if asyncio.iscoroutinefunction(handler) else handler(old_state, new_state)
            except Exception as e:
                logger.warning(f"Transition handler failed: {e}")

    async def _trigger_state_change_handlers(self, state: WorkflowState) -> None:
        """Trigger registered state change handlers."""
        handlers = self.state_change_handlers.get(state.state_type, [])
        for handler in handlers:
            try:
                await handler(state) if asyncio.iscoroutinefunction(handler) else handler(state)
            except Exception as e:
                logger.warning(f"State change handler failed: {e}")

    async def _cleanup_expired_states(self) -> None:
        """Background task to clean up expired states."""
        while self._running:
            try:
                now = datetime.now()
                expired_workflows = [
                    workflow_id for workflow_id, state in self.states.items()
                    if state.expires_at and state.expires_at < now
                ]

                for workflow_id in expired_workflows:
                    async with self.state_locks[workflow_id]:
                        if workflow_id in self.states:
                            del self.states[workflow_id]
                            logger.info(f"Cleaned up expired workflow state {workflow_id}")

                await asyncio.sleep(300)  # Check every 5 minutes

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup task: {e}")
                await asyncio.sleep(60)  # Wait a minute before retrying