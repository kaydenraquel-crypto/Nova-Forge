"""
Saga Orchestration Pattern Implementation
Coordinates distributed transactions with automatic compensation on failure
"""

import asyncio
import uuid
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Callable, Union, TypeVar, Generic
from dataclasses import dataclass, field
import logging
from abc import ABC, abstractmethod
import json

from .state_machine import (
    SagaState,
    SagaStateMachine,
    StateTransition,
    TransitionResult
)
from .compensations import (
    CompensationManager,
    CompensationStrategy,
    CompensationContext
)
from .persistence import (
    SagaPersistence,
    SagaRecord,
    StepRecord
)


logger = logging.getLogger(__name__)

T = TypeVar('T')


class SagaStatus(str, Enum):
    """Saga execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPENSATING = "compensating"
    COMPLETED = "completed"
    FAILED = "failed"
    COMPENSATED = "compensated"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    """Individual step status"""
    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    COMPENSATING = "compensating"
    COMPENSATED = "compensated"
    SKIPPED = "skipped"


@dataclass
class SagaContext:
    """Context passed through saga execution"""
    saga_id: str
    correlation_id: str
    initiated_by: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    variables: Dict[str, Any] = field(default_factory=dict)
    step_results: Dict[str, Any] = field(default_factory=dict)
    error: Optional[Exception] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def get_variable(self, key: str, default: Any = None) -> Any:
        """Get variable from context"""
        return self.variables.get(key, default)

    def set_variable(self, key: str, value: Any) -> None:
        """Set variable in context"""
        self.variables[key] = value
        self.updated_at = datetime.now(datetime.timezone.utc)

    def get_step_result(self, step_name: str) -> Optional[Any]:
        """Get result from a previous step"""
        return self.step_results.get(step_name)

    def set_step_result(self, step_name: str, result: Any) -> None:
        """Store step result"""
        self.step_results[step_name] = result
        self.updated_at = datetime.now(datetime.timezone.utc)


@dataclass
class SagaStep:
    """Individual saga step definition"""
    name: str
    action: Callable[[SagaContext], Any]
    compensation: Optional[Callable[[SagaContext], Any]] = None
    retry_policy: Optional['RetryPolicy'] = None
    timeout_seconds: Optional[float] = None
    depends_on: List[str] = field(default_factory=list)
    condition: Optional[Callable[[SagaContext], bool]] = None
    is_pivotal: bool = False  # Pivotal steps don't trigger compensation on failure
    allow_partial_success: bool = False

    async def execute(self, context: SagaContext) -> Any:
        """Execute the step action"""
        if self.condition and not await self._evaluate_condition(context):
            logger.info(f"Step {self.name} skipped due to condition")
            return None

        if self.timeout_seconds:
            return await asyncio.wait_for(
                self._execute_with_retry(context),
                timeout=self.timeout_seconds
            )
        else:
            return await self._execute_with_retry(context)

    async def compensate(self, context: SagaContext) -> Any:
        """Execute the compensation action"""
        if not self.compensation:
            logger.info(f"No compensation defined for step {self.name}")
            return None

        try:
            if asyncio.iscoroutinefunction(self.compensation):
                return await self.compensation(context)
            else:
                return self.compensation(context)
        except Exception as e:
            logger.error(f"Compensation failed for step {self.name}: {e}")
            raise

    async def _execute_with_retry(self, context: SagaContext) -> Any:
        """Execute action with retry policy"""
        if not self.retry_policy:
            return await self._execute_action(context)

        attempt = 0
        last_error = None

        while attempt < self.retry_policy.max_attempts:
            try:
                return await self._execute_action(context)
            except Exception as e:
                last_error = e
                attempt += 1

                if attempt >= self.retry_policy.max_attempts:
                    raise

                wait_time = self.retry_policy.get_wait_time(attempt)
                logger.warning(
                    f"Step {self.name} failed (attempt {attempt}), "
                    f"retrying in {wait_time}s: {e}"
                )
                await asyncio.sleep(wait_time)

        raise last_error

    async def _execute_action(self, context: SagaContext) -> Any:
        """Execute the actual action"""
        if asyncio.iscoroutinefunction(self.action):
            return await self.action(context)
        else:
            return self.action(context)

    async def _evaluate_condition(self, context: SagaContext) -> bool:
        """Evaluate step condition"""
        if asyncio.iscoroutinefunction(self.condition):
            return await self.condition(context)
        else:
            return self.condition(context)


@dataclass
class RetryPolicy:
    """Retry policy for saga steps"""
    max_attempts: int = 3
    initial_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True

    def get_wait_time(self, attempt: int) -> float:
        """Calculate wait time for retry attempt"""
        delay = min(
            self.initial_delay * (self.exponential_base ** (attempt - 1)),
            self.max_delay
        )

        if self.jitter:
            import random
            delay = delay * (0.5 + random.random())

        return delay


class SagaDefinition:
    """Saga workflow definition"""

    def __init__(
        self,
        name: str,
        description: str = "",
        timeout_seconds: Optional[float] = None,
        compensation_strategy: CompensationStrategy = CompensationStrategy.SEQUENTIAL
    ):
        self.name = name
        self.description = description
        self.timeout_seconds = timeout_seconds
        self.compensation_strategy = compensation_strategy
        self.steps: List[SagaStep] = []
        self.error_handlers: Dict[type, Callable] = {}
        self.hooks: Dict[str, List[Callable]] = {
            'before_saga': [],
            'after_saga': [],
            'before_step': [],
            'after_step': [],
            'on_compensation': []
        }

    def add_step(self, step: SagaStep) -> 'SagaDefinition':
        """Add a step to the saga"""
        self.steps.append(step)
        return self

    def add_error_handler(
        self,
        error_type: type,
        handler: Callable[[Exception, SagaContext], None]
    ) -> 'SagaDefinition':
        """Add an error handler for specific exception types"""
        self.error_handlers[error_type] = handler
        return self

    def add_hook(
        self,
        hook_type: str,
        hook: Callable[[SagaContext], None]
    ) -> 'SagaDefinition':
        """Add a lifecycle hook"""
        if hook_type in self.hooks:
            self.hooks[hook_type].append(hook)
        return self

    def validate(self) -> bool:
        """Validate saga definition"""
        # Check for circular dependencies
        for step in self.steps:
            if self._has_circular_dependency(step.name, step.depends_on, set()):
                raise ValueError(f"Circular dependency detected for step {step.name}")

        # Check all dependencies exist
        step_names = {step.name for step in self.steps}
        for step in self.steps:
            for dep in step.depends_on:
                if dep not in step_names:
                    raise ValueError(f"Step {step.name} depends on non-existent step {dep}")

        return True

    def _has_circular_dependency(
        self,
        step_name: str,
        depends_on: List[str],
        visited: set
    ) -> bool:
        """Check for circular dependencies"""
        if step_name in visited:
            return True

        visited.add(step_name)

        for dep in depends_on:
            dep_step = next((s for s in self.steps if s.name == dep), None)
            if dep_step and self._has_circular_dependency(dep, dep_step.depends_on, visited.copy()):
                return True

        return False


class SagaOrchestrator:
    """Main saga orchestrator"""

    def __init__(
        self,
        persistence: Optional[SagaPersistence] = None,
        compensation_manager: Optional[CompensationManager] = None,
        state_machine: Optional[SagaStateMachine] = None
    ):
        self.persistence = persistence or SagaPersistence()
        self.compensation_manager = compensation_manager or CompensationManager()
        self.state_machine = state_machine or SagaStateMachine()
        self.running_sagas: Dict[str, 'SagaExecution'] = {}

    async def execute(
        self,
        definition: SagaDefinition,
        initial_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None
    ) -> 'SagaExecution':
        """Execute a saga"""
        # Validate definition
        definition.validate()

        # Create saga execution
        saga_id = str(uuid.uuid4())
        context = SagaContext(
            saga_id=saga_id,
            correlation_id=correlation_id or str(uuid.uuid4()),
            initiated_by="system",  # Can be overridden
            variables=initial_context or {}
        )

        execution = SagaExecution(
            saga_id=saga_id,
            definition=definition,
            context=context,
            orchestrator=self
        )

        # Register execution
        self.running_sagas[saga_id] = execution

        # Persist initial state
        if self.persistence:
            await self.persistence.save_saga(
                SagaRecord(
                    saga_id=saga_id,
                    name=definition.name,
                    status=SagaStatus.PENDING,
                    context=context,
                    created_at=context.created_at
                )
            )

        # Start execution
        asyncio.create_task(execution.run())

        return execution

    async def get_saga(self, saga_id: str) -> Optional['SagaExecution']:
        """Get running saga by ID"""
        return self.running_sagas.get(saga_id)

    async def cancel_saga(self, saga_id: str) -> bool:
        """Cancel a running saga"""
        execution = self.running_sagas.get(saga_id)
        if execution:
            return await execution.cancel()
        return False

    async def recover_saga(self, saga_id: str) -> Optional['SagaExecution']:
        """Recover a saga from persistent storage"""
        if not self.persistence:
            return None

        record = await self.persistence.get_saga(saga_id)
        if not record:
            return None

        # Recreate execution from record
        # This would need the original definition
        # Implementation depends on how definitions are stored/retrieved
        pass


class SagaExecution:
    """Saga execution instance"""

    def __init__(
        self,
        saga_id: str,
        definition: SagaDefinition,
        context: SagaContext,
        orchestrator: SagaOrchestrator
    ):
        self.saga_id = saga_id
        self.definition = definition
        self.context = context
        self.orchestrator = orchestrator
        self.status = SagaStatus.PENDING
        self.completed_steps: List[str] = []
        self.failed_step: Optional[str] = None
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self._cancel_event = asyncio.Event()

    async def run(self) -> None:
        """Execute the saga"""
        self.status = SagaStatus.RUNNING
        self.start_time = datetime.now(datetime.timezone.utc)

        try:
            # Run before_saga hooks
            await self._run_hooks('before_saga')

            # Execute with timeout if specified
            if self.definition.timeout_seconds:
                await asyncio.wait_for(
                    self._execute_steps(),
                    timeout=self.definition.timeout_seconds
                )
            else:
                await self._execute_steps()

            # Mark as completed
            self.status = SagaStatus.COMPLETED

            # Run after_saga hooks
            await self._run_hooks('after_saga')

        except asyncio.TimeoutError:
            self.status = SagaStatus.TIMEOUT
            await self._handle_failure(TimeoutError("Saga execution timed out"))

        except Exception as e:
            self.status = SagaStatus.FAILED
            self.context.error = e
            await self._handle_failure(e)

        finally:
            self.end_time = datetime.now(datetime.timezone.utc)

            # Persist final state
            if self.orchestrator.persistence:
                await self.orchestrator.persistence.update_saga_status(
                    self.saga_id,
                    self.status,
                    self.context
                )

            # Remove from running sagas
            self.orchestrator.running_sagas.pop(self.saga_id, None)

    async def _execute_steps(self) -> None:
        """Execute saga steps in order"""
        executed_steps = set()

        while len(executed_steps) < len(self.definition.steps):
            # Check for cancellation
            if self._cancel_event.is_set():
                raise asyncio.CancelledError("Saga execution cancelled")

            # Find next executable steps
            executable_steps = self._get_executable_steps(executed_steps)

            if not executable_steps:
                # No more steps to execute or deadlock
                break

            # Execute steps (potentially in parallel)
            tasks = []
            for step in executable_steps:
                tasks.append(self._execute_step(step))

            # Wait for all parallel steps to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Check for failures
            for step, result in zip(executable_steps, results):
                if isinstance(result, Exception):
                    self.failed_step = step.name
                    raise result

                executed_steps.add(step.name)
                self.completed_steps.append(step.name)
                self.context.set_step_result(step.name, result)

    async def _execute_step(self, step: SagaStep) -> Any:
        """Execute a single step"""
        logger.info(f"Executing step {step.name} in saga {self.saga_id}")

        # Run before_step hooks
        await self._run_hooks('before_step', step)

        # Update state machine
        if self.orchestrator.state_machine:
            transition = StateTransition(
                from_state=SagaState.EXECUTING,
                to_state=SagaState.EXECUTING,
                step_name=step.name
            )
            await self.orchestrator.state_machine.transition(self.saga_id, transition)

        # Persist step start
        if self.orchestrator.persistence:
            await self.orchestrator.persistence.save_step(
                StepRecord(
                    saga_id=self.saga_id,
                    step_name=step.name,
                    status=StepStatus.EXECUTING,
                    started_at=datetime.now(datetime.timezone.utc)
                )
            )

        try:
            # Execute the step
            result = await step.execute(self.context)

            # Persist step completion
            if self.orchestrator.persistence:
                await self.orchestrator.persistence.update_step_status(
                    self.saga_id,
                    step.name,
                    StepStatus.COMPLETED,
                    result
                )

            # Run after_step hooks
            await self._run_hooks('after_step', step)

            logger.info(f"Step {step.name} completed successfully")
            return result

        except Exception as e:
            logger.error(f"Step {step.name} failed: {e}")

            # Persist step failure
            if self.orchestrator.persistence:
                await self.orchestrator.persistence.update_step_status(
                    self.saga_id,
                    step.name,
                    StepStatus.FAILED,
                    error=str(e)
                )

            # Check if step is pivotal
            if step.is_pivotal:
                logger.info(f"Pivotal step {step.name} failed, not triggering compensation")
                return None

            raise

    def _get_executable_steps(self, executed: set) -> List[SagaStep]:
        """Get steps that can be executed now"""
        executable = []

        for step in self.definition.steps:
            if step.name in executed:
                continue

            # Check if all dependencies are satisfied
            if all(dep in executed for dep in step.depends_on):
                executable.append(step)

        return executable

    async def _handle_failure(self, error: Exception) -> None:
        """Handle saga failure"""
        logger.error(f"Saga {self.saga_id} failed: {error}")

        # Run error handlers
        for error_type, handler in self.definition.error_handlers.items():
            if isinstance(error, error_type):
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(error, self.context)
                    else:
                        handler(error, self.context)
                except Exception as e:
                    logger.error(f"Error handler failed: {e}")

        # Start compensation
        await self._compensate()

    async def _compensate(self) -> None:
        """Run compensation for executed steps"""
        self.status = SagaStatus.COMPENSATING

        # Run on_compensation hooks
        await self._run_hooks('on_compensation')

        # Create compensation context
        comp_context = CompensationContext(
            saga_id=self.saga_id,
            failed_step=self.failed_step,
            completed_steps=self.completed_steps,
            strategy=self.definition.compensation_strategy
        )

        # Get compensation plan
        steps_to_compensate = self._get_compensation_order()

        # Execute compensations
        try:
            for step_name in steps_to_compensate:
                step = next(s for s in self.definition.steps if s.name == step_name)

                if step.compensation:
                    logger.info(f"Compensating step {step_name}")

                    # Update persistence
                    if self.orchestrator.persistence:
                        await self.orchestrator.persistence.update_step_status(
                            self.saga_id,
                            step_name,
                            StepStatus.COMPENSATING
                        )

                    # Execute compensation
                    await self.orchestrator.compensation_manager.compensate(
                        step,
                        self.context,
                        comp_context
                    )

                    # Update persistence
                    if self.orchestrator.persistence:
                        await self.orchestrator.persistence.update_step_status(
                            self.saga_id,
                            step_name,
                            StepStatus.COMPENSATED
                        )

            self.status = SagaStatus.COMPENSATED
            logger.info(f"Saga {self.saga_id} compensated successfully")

        except Exception as e:
            logger.error(f"Compensation failed for saga {self.saga_id}: {e}")
            self.status = SagaStatus.FAILED

    def _get_compensation_order(self) -> List[str]:
        """Get order for compensation based on strategy"""
        if self.definition.compensation_strategy == CompensationStrategy.SEQUENTIAL:
            # Reverse order of execution
            return list(reversed(self.completed_steps))
        elif self.definition.compensation_strategy == CompensationStrategy.PARALLEL:
            # All at once (handled by caller)
            return self.completed_steps
        elif self.definition.compensation_strategy == CompensationStrategy.SELECTIVE:
            # Only compensate steps that have compensations
            return [
                s for s in reversed(self.completed_steps)
                if any(step.name == s and step.compensation for step in self.definition.steps)
            ]
        else:
            return list(reversed(self.completed_steps))

    async def _run_hooks(self, hook_type: str, *args) -> None:
        """Run lifecycle hooks"""
        for hook in self.definition.hooks.get(hook_type, []):
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(self.context, *args)
                else:
                    hook(self.context, *args)
            except Exception as e:
                logger.error(f"Hook {hook_type} failed: {e}")

    async def cancel(self) -> bool:
        """Cancel the saga execution"""
        if self.status not in [SagaStatus.RUNNING]:
            return False

        self._cancel_event.set()
        self.status = SagaStatus.CANCELLED

        # Trigger compensation for completed steps
        await self._compensate()

        return True

    async def get_status(self) -> Dict[str, Any]:
        """Get current saga status"""
        return {
            'saga_id': self.saga_id,
            'name': self.definition.name,
            'status': self.status.value,
            'completed_steps': self.completed_steps,
            'failed_step': self.failed_step,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'context': {
                'variables': self.context.variables,
                'step_results': self.context.step_results,
                'error': str(self.context.error) if self.context.error else None
            }
        }


# Saga builder for fluent API
class SagaBuilder:
    """Fluent API for building saga definitions"""

    def __init__(self, name: str):
        self.definition = SagaDefinition(name)
        self._current_step: Optional[SagaStep] = None

    def description(self, desc: str) -> 'SagaBuilder':
        """Set saga description"""
        self.definition.description = desc
        return self

    def timeout(self, seconds: float) -> 'SagaBuilder':
        """Set saga timeout"""
        self.definition.timeout_seconds = seconds
        return self

    def compensation_strategy(self, strategy: CompensationStrategy) -> 'SagaBuilder':
        """Set compensation strategy"""
        self.definition.compensation_strategy = strategy
        return self

    def step(
        self,
        name: str,
        action: Callable[[SagaContext], Any]
    ) -> 'SagaBuilder':
        """Add a new step"""
        if self._current_step:
            self.definition.add_step(self._current_step)

        self._current_step = SagaStep(name=name, action=action)
        return self

    def compensate_with(self, compensation: Callable[[SagaContext], Any]) -> 'SagaBuilder':
        """Set compensation for current step"""
        if self._current_step:
            self._current_step.compensation = compensation
        return self

    def retry(self, policy: RetryPolicy) -> 'SagaBuilder':
        """Set retry policy for current step"""
        if self._current_step:
            self._current_step.retry_policy = policy
        return self

    def depends_on(self, *step_names: str) -> 'SagaBuilder':
        """Set dependencies for current step"""
        if self._current_step:
            self._current_step.depends_on = list(step_names)
        return self

    def when(self, condition: Callable[[SagaContext], bool]) -> 'SagaBuilder':
        """Set condition for current step"""
        if self._current_step:
            self._current_step.condition = condition
        return self

    def pivotal(self) -> 'SagaBuilder':
        """Mark current step as pivotal"""
        if self._current_step:
            self._current_step.is_pivotal = True
        return self

    def on_error(self, error_type: type, handler: Callable) -> 'SagaBuilder':
        """Add error handler"""
        self.definition.add_error_handler(error_type, handler)
        return self

    def before_saga(self, hook: Callable) -> 'SagaBuilder':
        """Add before_saga hook"""
        self.definition.add_hook('before_saga', hook)
        return self

    def after_saga(self, hook: Callable) -> 'SagaBuilder':
        """Add after_saga hook"""
        self.definition.add_hook('after_saga', hook)
        return self

    def build(self) -> SagaDefinition:
        """Build the saga definition"""
        if self._current_step:
            self.definition.add_step(self._current_step)

        self.definition.validate()
        return self.definition