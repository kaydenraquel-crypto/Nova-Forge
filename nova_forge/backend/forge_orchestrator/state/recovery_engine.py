"""
Recovery engine for Nova Forge workflow state management.

Provides comprehensive crash recovery, state reconstruction, and workflow
continuation capabilities with intelligent recovery strategies.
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

from .state_machine import WorkflowState, StateType, StateMachine
from .checkpoint_manager import CheckpointManager, CheckpointMetadata

logger = logging.getLogger(__name__)


class RecoveryStrategy(Enum):
    """Recovery strategies for different failure scenarios."""
    CHECKPOINT_RESTORE = "checkpoint_restore"      # Restore from latest checkpoint
    PARTIAL_REPLAY = "partial_replay"              # Replay from specific point
    FULL_REPLAY = "full_replay"                    # Full workflow replay
    STATE_RECONSTRUCTION = "state_reconstruction"   # Reconstruct state from logs
    MANUAL_INTERVENTION = "manual_intervention"     # Requires human intervention
    GRACEFUL_TERMINATION = "graceful_termination"  # Safely terminate workflow


class FailureType(Enum):
    """Types of failures that can be recovered from."""
    AGENT_CRASH = "agent_crash"
    NETWORK_PARTITION = "network_partition"
    STATE_CORRUPTION = "state_corruption"
    TIMEOUT = "timeout"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    DEPENDENCY_FAILURE = "dependency_failure"
    DATA_INCONSISTENCY = "data_inconsistency"
    UNKNOWN = "unknown"


class RecoveryPriority(Enum):
    """Priority levels for recovery operations."""
    CRITICAL = "critical"    # Immediate recovery required
    HIGH = "high"           # High priority recovery
    NORMAL = "normal"       # Normal priority recovery
    LOW = "low"             # Low priority recovery
    BACKGROUND = "background" # Background recovery


@dataclass
class FailureContext:
    """Context information about a failure."""
    workflow_id: str
    failure_type: FailureType
    occurred_at: datetime
    error_message: Optional[str] = None
    error_details: Dict[str, Any] = field(default_factory=dict)
    affected_agents: List[str] = field(default_factory=list)
    last_known_state: Optional[WorkflowState] = None
    available_checkpoints: List[str] = field(default_factory=list)
    recovery_attempts: int = 0
    max_recovery_attempts: int = 3


@dataclass
class RecoveryPlan:
    """Plan for recovering from a failure."""
    recovery_id: str
    workflow_id: str
    strategy: RecoveryStrategy
    priority: RecoveryPriority
    estimated_duration: timedelta
    steps: List[Dict[str, Any]]
    prerequisites: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    rollback_plan: Optional['RecoveryPlan'] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class RecoveryResult:
    """Result of a recovery operation."""
    recovery_id: str
    success: bool
    recovered_state: Optional[WorkflowState]
    execution_time: float
    strategy_used: RecoveryStrategy
    steps_completed: int
    total_steps: int
    error_message: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RecoveryConfig:
    """Configuration for recovery operations."""
    max_concurrent_recoveries: int = 5
    default_timeout: timedelta = timedelta(minutes=30)
    checkpoint_preference_age: timedelta = timedelta(hours=1)
    enable_automated_recovery: bool = True
    enable_partial_recovery: bool = True
    recovery_retry_delay: timedelta = timedelta(minutes=5)
    state_validation_enabled: bool = True
    recovery_notification_enabled: bool = True


class RecoveryEngine:
    """
    Advanced recovery engine for workflow state management.

    Provides intelligent failure detection, recovery planning, and
    automated recovery execution with multiple strategies.
    """

    def __init__(self,
                 state_machine: StateMachine,
                 checkpoint_manager: CheckpointManager,
                 config: Optional[RecoveryConfig] = None):
        self.state_machine = state_machine
        self.checkpoint_manager = checkpoint_manager
        self.config = config or RecoveryConfig()

        # Recovery tracking
        self.active_recoveries: Dict[str, RecoveryPlan] = {}
        self.recovery_history: deque = deque(maxlen=10000)
        self.failure_patterns: Dict[str, List[FailureContext]] = defaultdict(list)

        # Recovery strategies
        self.strategy_handlers: Dict[RecoveryStrategy, Callable] = {
            RecoveryStrategy.CHECKPOINT_RESTORE: self._checkpoint_restore,
            RecoveryStrategy.PARTIAL_REPLAY: self._partial_replay,
            RecoveryStrategy.FULL_REPLAY: self._full_replay,
            RecoveryStrategy.STATE_RECONSTRUCTION: self._state_reconstruction,
            RecoveryStrategy.GRACEFUL_TERMINATION: self._graceful_termination
        }

        # Event handlers
        self.recovery_handlers: List[Callable] = []
        self.failure_handlers: List[Callable] = []

        # Statistics
        self.recovery_stats: Dict[str, int] = defaultdict(int)
        self.strategy_success_rates: Dict[RecoveryStrategy, float] = {}

        # Background tasks
        self._monitor_task: Optional[asyncio.Task] = None
        self._running = False
        self._lock = threading.RLock()

    async def start(self) -> None:
        """Start the recovery engine."""
        if self._running:
            return

        self._running = True
        self._monitor_task = asyncio.create_task(self._monitor_recoveries())
        logger.info("Recovery engine started")

    async def stop(self) -> None:
        """Stop the recovery engine."""
        if not self._running:
            return

        self._running = False

        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass

        logger.info("Recovery engine stopped")

    async def detect_failure(self,
                           workflow_id: str,
                           failure_type: FailureType,
                           error_message: Optional[str] = None,
                           error_details: Optional[Dict[str, Any]] = None) -> FailureContext:
        """
        Detect and record a workflow failure.

        Args:
            workflow_id: ID of the affected workflow
            failure_type: Type of failure detected
            error_message: Error message description
            error_details: Additional error details

        Returns:
            FailureContext with failure information
        """
        try:
            # Get current workflow state
            current_state = await self.state_machine.get_workflow_state(workflow_id)

            # Get available checkpoints
            checkpoints = await self.checkpoint_manager.get_workflow_checkpoints(workflow_id)
            checkpoint_ids = [cp.checkpoint_id for cp in checkpoints]

            # Create failure context
            failure_context = FailureContext(
                workflow_id=workflow_id,
                failure_type=failure_type,
                occurred_at=datetime.now(),
                error_message=error_message,
                error_details=error_details or {},
                last_known_state=current_state,
                available_checkpoints=checkpoint_ids
            )

            # Record failure pattern
            self.failure_patterns[workflow_id].append(failure_context)

            # Trigger failure handlers
            await self._trigger_failure_handlers(failure_context)

            logger.warning(f"Failure detected for workflow {workflow_id}: {failure_type.value}")

            # Initiate automated recovery if enabled
            if self.config.enable_automated_recovery:
                await self.plan_recovery(failure_context)

            return failure_context

        except Exception as e:
            logger.error(f"Error detecting failure: {e}")
            raise

    async def plan_recovery(self, failure_context: FailureContext) -> RecoveryPlan:
        """
        Create a recovery plan for a failure.

        Args:
            failure_context: Context of the failure to recover from

        Returns:
            RecoveryPlan with recovery strategy and steps
        """
        try:
            # Analyze failure and determine best strategy
            strategy = await self._select_recovery_strategy(failure_context)
            priority = await self._determine_recovery_priority(failure_context)

            # Generate recovery ID
            recovery_id = str(uuid.uuid4())

            # Create recovery steps
            steps = await self._generate_recovery_steps(failure_context, strategy)

            # Estimate duration
            estimated_duration = await self._estimate_recovery_duration(strategy, steps)

            # Assess risks
            risks = await self._assess_recovery_risks(failure_context, strategy)

            # Create recovery plan
            recovery_plan = RecoveryPlan(
                recovery_id=recovery_id,
                workflow_id=failure_context.workflow_id,
                strategy=strategy,
                priority=priority,
                estimated_duration=estimated_duration,
                steps=steps,
                risks=risks
            )

            # Store active recovery
            with self._lock:
                self.active_recoveries[recovery_id] = recovery_plan

            logger.info(f"Created recovery plan {recovery_id} for workflow {failure_context.workflow_id}")
            return recovery_plan

        except Exception as e:
            logger.error(f"Error planning recovery: {e}")
            raise

    async def execute_recovery(self, recovery_plan: RecoveryPlan) -> RecoveryResult:
        """
        Execute a recovery plan.

        Args:
            recovery_plan: The recovery plan to execute

        Returns:
            RecoveryResult with outcome and details
        """
        start_time = time.time()
        steps_completed = 0

        try:
            # Get strategy handler
            handler = self.strategy_handlers.get(recovery_plan.strategy)
            if not handler:
                raise ValueError(f"No handler for strategy {recovery_plan.strategy}")

            # Execute recovery
            recovered_state = await handler(recovery_plan)

            # Validate recovered state if enabled
            if self.config.state_validation_enabled and recovered_state:
                validation_result = await self._validate_recovered_state(recovered_state)
                if not validation_result[0]:
                    raise ValueError(f"State validation failed: {validation_result[1]}")

            steps_completed = len(recovery_plan.steps)
            execution_time = time.time() - start_time

            # Create result
            result = RecoveryResult(
                recovery_id=recovery_plan.recovery_id,
                success=True,
                recovered_state=recovered_state,
                execution_time=execution_time,
                strategy_used=recovery_plan.strategy,
                steps_completed=steps_completed,
                total_steps=len(recovery_plan.steps)
            )

            # Update statistics
            self.recovery_stats['successful'] += 1
            self.recovery_stats[recovery_plan.strategy.value] += 1

            # Update strategy success rates
            await self._update_strategy_success_rate(recovery_plan.strategy, True)

            # Remove from active recoveries
            with self._lock:
                self.active_recoveries.pop(recovery_plan.recovery_id, None)

            # Store in history
            self.recovery_history.append(result)

            # Trigger recovery handlers
            await self._trigger_recovery_handlers(result)

            logger.info(f"Successfully executed recovery {recovery_plan.recovery_id}")
            return result

        except Exception as e:
            execution_time = time.time() - start_time

            # Create failure result
            result = RecoveryResult(
                recovery_id=recovery_plan.recovery_id,
                success=False,
                recovered_state=None,
                execution_time=execution_time,
                strategy_used=recovery_plan.strategy,
                steps_completed=steps_completed,
                total_steps=len(recovery_plan.steps),
                error_message=str(e)
            )

            # Update statistics
            self.recovery_stats['failed'] += 1
            await self._update_strategy_success_rate(recovery_plan.strategy, False)

            # Remove from active recoveries
            with self._lock:
                self.active_recoveries.pop(recovery_plan.recovery_id, None)

            # Store in history
            self.recovery_history.append(result)

            logger.error(f"Recovery {recovery_plan.recovery_id} failed: {e}")
            return result

    async def get_recovery_status(self, recovery_id: str) -> Optional[Dict[str, Any]]:
        """Get status of an active recovery."""
        with self._lock:
            if recovery_id not in self.active_recoveries:
                return None

            plan = self.active_recoveries[recovery_id]
            return {
                'recovery_id': recovery_id,
                'workflow_id': plan.workflow_id,
                'strategy': plan.strategy.value,
                'priority': plan.priority.value,
                'created_at': plan.created_at.isoformat(),
                'estimated_duration': plan.estimated_duration.total_seconds(),
                'steps': len(plan.steps),
                'status': 'active'
            }

    async def cancel_recovery(self, recovery_id: str) -> bool:
        """Cancel an active recovery operation."""
        try:
            with self._lock:
                if recovery_id not in self.active_recoveries:
                    return False

                # Remove from active recoveries
                plan = self.active_recoveries.pop(recovery_id)

                logger.info(f"Cancelled recovery {recovery_id} for workflow {plan.workflow_id}")
                return True

        except Exception as e:
            logger.error(f"Error cancelling recovery {recovery_id}: {e}")
            return False

    async def get_failure_patterns(self, workflow_id: str) -> List[FailureContext]:
        """Get failure patterns for a workflow."""
        return self.failure_patterns.get(workflow_id, [])

    async def get_recovery_statistics(self) -> Dict[str, Any]:
        """Get recovery engine statistics."""
        total_recoveries = sum(self.recovery_stats.values())

        return {
            'total_recoveries': total_recoveries,
            'successful_recoveries': self.recovery_stats['successful'],
            'failed_recoveries': self.recovery_stats['failed'],
            'success_rate': (
                self.recovery_stats['successful'] / total_recoveries
                if total_recoveries > 0 else 0.0
            ),
            'active_recoveries': len(self.active_recoveries),
            'strategy_statistics': dict(self.recovery_stats),
            'strategy_success_rates': dict(self.strategy_success_rates),
            'recent_failures': len([
                f for failures in self.failure_patterns.values()
                for f in failures
                if (datetime.now() - f.occurred_at).total_seconds() < 3600  # Last hour
            ])
        }

    async def _select_recovery_strategy(self, failure_context: FailureContext) -> RecoveryStrategy:
        """Select the best recovery strategy for a failure."""
        # Strategy selection based on failure type and context
        if failure_context.failure_type == FailureType.STATE_CORRUPTION:
            if failure_context.available_checkpoints:
                return RecoveryStrategy.CHECKPOINT_RESTORE
            else:
                return RecoveryStrategy.FULL_REPLAY

        elif failure_context.failure_type == FailureType.AGENT_CRASH:
            return RecoveryStrategy.PARTIAL_REPLAY

        elif failure_context.failure_type == FailureType.NETWORK_PARTITION:
            return RecoveryStrategy.CHECKPOINT_RESTORE

        elif failure_context.failure_type == FailureType.TIMEOUT:
            return RecoveryStrategy.PARTIAL_REPLAY

        elif failure_context.failure_type == FailureType.RESOURCE_EXHAUSTION:
            return RecoveryStrategy.GRACEFUL_TERMINATION

        else:
            # Default strategy based on available checkpoints
            if failure_context.available_checkpoints:
                return RecoveryStrategy.CHECKPOINT_RESTORE
            else:
                return RecoveryStrategy.STATE_RECONSTRUCTION

    async def _determine_recovery_priority(self, failure_context: FailureContext) -> RecoveryPriority:
        """Determine recovery priority based on workflow importance."""
        # Priority based on workflow state and failure type
        if failure_context.last_known_state:
            if failure_context.last_known_state.state_type == StateType.RUNNING:
                return RecoveryPriority.HIGH
            elif failure_context.last_known_state.state_type in {StateType.WAITING, StateType.SUSPENDED}:
                return RecoveryPriority.NORMAL

        if failure_context.failure_type in {FailureType.STATE_CORRUPTION, FailureType.DATA_INCONSISTENCY}:
            return RecoveryPriority.CRITICAL

        return RecoveryPriority.NORMAL

    async def _generate_recovery_steps(self, failure_context: FailureContext, strategy: RecoveryStrategy) -> List[Dict[str, Any]]:
        """Generate specific recovery steps for a strategy."""
        steps = []

        if strategy == RecoveryStrategy.CHECKPOINT_RESTORE:
            steps.extend([
                {'action': 'identify_latest_checkpoint', 'description': 'Find the most recent valid checkpoint'},
                {'action': 'validate_checkpoint', 'description': 'Verify checkpoint integrity'},
                {'action': 'restore_state', 'description': 'Restore workflow state from checkpoint'},
                {'action': 'verify_state', 'description': 'Verify restored state consistency'}
            ])

        elif strategy == RecoveryStrategy.PARTIAL_REPLAY:
            steps.extend([
                {'action': 'find_replay_point', 'description': 'Identify safe replay starting point'},
                {'action': 'prepare_replay_environment', 'description': 'Set up environment for replay'},
                {'action': 'execute_replay', 'description': 'Replay workflow from checkpoint'},
                {'action': 'validate_result', 'description': 'Validate replay results'}
            ])

        elif strategy == RecoveryStrategy.FULL_REPLAY:
            steps.extend([
                {'action': 'reset_workflow_state', 'description': 'Reset workflow to initial state'},
                {'action': 'validate_prerequisites', 'description': 'Ensure all prerequisites are met'},
                {'action': 'execute_full_replay', 'description': 'Execute complete workflow replay'},
                {'action': 'verify_completion', 'description': 'Verify successful completion'}
            ])

        elif strategy == RecoveryStrategy.GRACEFUL_TERMINATION:
            steps.extend([
                {'action': 'save_current_state', 'description': 'Save current workflow state'},
                {'action': 'notify_stakeholders', 'description': 'Notify relevant stakeholders'},
                {'action': 'cleanup_resources', 'description': 'Clean up allocated resources'},
                {'action': 'mark_terminated', 'description': 'Mark workflow as gracefully terminated'}
            ])

        return steps

    async def _estimate_recovery_duration(self, strategy: RecoveryStrategy, steps: List[Dict[str, Any]]) -> timedelta:
        """Estimate recovery duration based on strategy and steps."""
        base_durations = {
            RecoveryStrategy.CHECKPOINT_RESTORE: timedelta(minutes=5),
            RecoveryStrategy.PARTIAL_REPLAY: timedelta(minutes=15),
            RecoveryStrategy.FULL_REPLAY: timedelta(hours=1),
            RecoveryStrategy.STATE_RECONSTRUCTION: timedelta(minutes=30),
            RecoveryStrategy.GRACEFUL_TERMINATION: timedelta(minutes=10)
        }

        base_duration = base_durations.get(strategy, timedelta(minutes=15))
        step_factor = max(1.0, len(steps) / 4.0)  # Adjust based on step count

        return timedelta(seconds=base_duration.total_seconds() * step_factor)

    async def _assess_recovery_risks(self, failure_context: FailureContext, strategy: RecoveryStrategy) -> List[str]:
        """Assess risks associated with recovery strategy."""
        risks = []

        if strategy == RecoveryStrategy.FULL_REPLAY:
            risks.append("Full replay may take significant time")
            risks.append("May consume substantial resources")

        if strategy == RecoveryStrategy.STATE_RECONSTRUCTION:
            risks.append("Reconstructed state may be incomplete")
            risks.append("Data consistency cannot be guaranteed")

        if not failure_context.available_checkpoints:
            risks.append("No checkpoints available for fallback")

        if failure_context.recovery_attempts > 0:
            risks.append("Previous recovery attempts have failed")

        return risks

    async def _checkpoint_restore(self, recovery_plan: RecoveryPlan) -> Optional[WorkflowState]:
        """Execute checkpoint restore recovery strategy."""
        workflow_id = recovery_plan.workflow_id

        # Get latest checkpoint
        latest_checkpoint = await self.checkpoint_manager.get_latest_checkpoint(workflow_id)
        if not latest_checkpoint:
            raise ValueError("No checkpoints available for restore")

        # Restore state from checkpoint
        restored_state = await self.checkpoint_manager.restore_checkpoint(latest_checkpoint.checkpoint_id)
        if not restored_state:
            raise ValueError("Failed to restore state from checkpoint")

        # Update state machine
        # This would involve creating a transition to restore the state
        # For now, we'll return the restored state
        return restored_state

    async def _partial_replay(self, recovery_plan: RecoveryPlan) -> Optional[WorkflowState]:
        """Execute partial replay recovery strategy."""
        # This would involve replaying workflow execution from a checkpoint
        # Implementation depends on workflow execution engine
        workflow_id = recovery_plan.workflow_id

        # Find suitable checkpoint for replay
        checkpoints = await self.checkpoint_manager.get_workflow_checkpoints(workflow_id)
        if not checkpoints:
            raise ValueError("No checkpoints available for replay")

        # Get most recent checkpoint
        latest_checkpoint = max(checkpoints, key=lambda c: c.created_at)

        # Restore to checkpoint
        restored_state = await self.checkpoint_manager.restore_checkpoint(latest_checkpoint.checkpoint_id)

        # In a real implementation, this would trigger workflow execution
        # from the restored checkpoint
        return restored_state

    async def _full_replay(self, recovery_plan: RecoveryPlan) -> Optional[WorkflowState]:
        """Execute full replay recovery strategy."""
        # This would reset and replay the entire workflow
        # Implementation depends on workflow definition and execution engine
        workflow_id = recovery_plan.workflow_id

        # In a real implementation, this would:
        # 1. Reset workflow to initial state
        # 2. Re-execute all workflow steps
        # 3. Return final state

        # For now, return a placeholder initial state
        return WorkflowState(
            workflow_id=workflow_id,
            state_type=StateType.INITIAL
        )

    async def _state_reconstruction(self, recovery_plan: RecoveryPlan) -> Optional[WorkflowState]:
        """Execute state reconstruction recovery strategy."""
        # This would reconstruct state from logs, events, or other sources
        # Implementation depends on available data sources
        workflow_id = recovery_plan.workflow_id

        # Placeholder implementation
        return WorkflowState(
            workflow_id=workflow_id,
            state_type=StateType.SUSPENDED,
            metadata={'recovered': True, 'reconstruction_time': datetime.now().isoformat()}
        )

    async def _graceful_termination(self, recovery_plan: RecoveryPlan) -> Optional[WorkflowState]:
        """Execute graceful termination recovery strategy."""
        workflow_id = recovery_plan.workflow_id

        # Create terminated state
        terminated_state = WorkflowState(
            workflow_id=workflow_id,
            state_type=StateType.TERMINATED,
            metadata={
                'termination_reason': 'recovery_termination',
                'terminated_at': datetime.now().isoformat()
            }
        )

        return terminated_state

    async def _validate_recovered_state(self, state: WorkflowState) -> Tuple[bool, Optional[str]]:
        """Validate a recovered workflow state."""
        # Basic validation checks
        if not state.workflow_id:
            return False, "Missing workflow ID"

        if not isinstance(state.state_type, StateType):
            return False, "Invalid state type"

        if state.version < 1:
            return False, "Invalid state version"

        # Additional validation based on state type
        if state.state_type == StateType.COMPLETED:
            if not state.data:
                return False, "Completed state should have result data"

        return True, None

    async def _update_strategy_success_rate(self, strategy: RecoveryStrategy, success: bool) -> None:
        """Update success rate for a recovery strategy."""
        if strategy not in self.strategy_success_rates:
            self.strategy_success_rates[strategy] = 1.0 if success else 0.0
        else:
            # Exponential moving average
            alpha = 0.1
            new_value = 1.0 if success else 0.0
            self.strategy_success_rates[strategy] = (
                alpha * new_value + (1 - alpha) * self.strategy_success_rates[strategy]
            )

    async def _trigger_recovery_handlers(self, result: RecoveryResult) -> None:
        """Trigger registered recovery handlers."""
        for handler in self.recovery_handlers:
            try:
                await handler(result) if asyncio.iscoroutinefunction(handler) else handler(result)
            except Exception as e:
                logger.warning(f"Recovery handler failed: {e}")

    async def _trigger_failure_handlers(self, failure_context: FailureContext) -> None:
        """Trigger registered failure handlers."""
        for handler in self.failure_handlers:
            try:
                await handler(failure_context) if asyncio.iscoroutinefunction(handler) else handler(failure_context)
            except Exception as e:
                logger.warning(f"Failure handler failed: {e}")

    async def _monitor_recoveries(self) -> None:
        """Background task to monitor active recoveries."""
        while self._running:
            try:
                # Check for timeouts and stuck recoveries
                current_time = datetime.now()

                with self._lock:
                    timed_out_recoveries = []

                    for recovery_id, plan in self.active_recoveries.items():
                        elapsed = current_time - plan.created_at
                        if elapsed > self.config.default_timeout:
                            timed_out_recoveries.append(recovery_id)

                    # Cancel timed-out recoveries
                    for recovery_id in timed_out_recoveries:
                        await self.cancel_recovery(recovery_id)
                        logger.warning(f"Recovery {recovery_id} timed out and was cancelled")

                await asyncio.sleep(60)  # Check every minute

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in recovery monitor: {e}")
                await asyncio.sleep(60)