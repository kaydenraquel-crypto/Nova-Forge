"""
Compensation Management for Saga Pattern
Handles rollback and compensation logic for failed distributed transactions
"""

import asyncio
import logging
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import json


logger = logging.getLogger(__name__)


class CompensationStrategy(str, Enum):
    """Strategy for executing compensations"""
    SEQUENTIAL = "sequential"      # Execute in reverse order
    PARALLEL = "parallel"          # Execute all at once
    SELECTIVE = "selective"        # Only compensate certain steps
    CASCADING = "cascading"        # Compensate with dependencies
    CUSTOM = "custom"              # Custom compensation logic


class CompensationStatus(str, Enum):
    """Status of compensation execution"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"
    SKIPPED = "skipped"


@dataclass
class CompensationContext:
    """Context for compensation execution"""
    saga_id: str
    failed_step: Optional[str] = None
    completed_steps: List[str] = field(default_factory=list)
    compensated_steps: List[str] = field(default_factory=list)
    failed_compensations: List[str] = field(default_factory=list)
    strategy: CompensationStrategy = CompensationStrategy.SEQUENTIAL
    metadata: Dict[str, Any] = field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[Exception] = None

    def mark_compensated(self, step_name: str) -> None:
        """Mark a step as compensated"""
        if step_name not in self.compensated_steps:
            self.compensated_steps.append(step_name)

    def mark_failed(self, step_name: str, error: Exception) -> None:
        """Mark a compensation as failed"""
        if step_name not in self.failed_compensations:
            self.failed_compensations.append(step_name)
        self.error = error

    def is_compensated(self, step_name: str) -> bool:
        """Check if a step has been compensated"""
        return step_name in self.compensated_steps

    def get_status(self) -> CompensationStatus:
        """Get overall compensation status"""
        if not self.started_at:
            return CompensationStatus.PENDING
        elif not self.completed_at:
            return CompensationStatus.RUNNING
        elif self.failed_compensations:
            if self.compensated_steps:
                return CompensationStatus.PARTIAL
            else:
                return CompensationStatus.FAILED
        elif not self.compensated_steps:
            return CompensationStatus.SKIPPED
        else:
            return CompensationStatus.COMPLETED


@dataclass
class CompensationAction:
    """Individual compensation action"""
    step_name: str
    action: Callable[[Any], Any]
    priority: int = 0
    timeout_seconds: Optional[float] = None
    retry_attempts: int = 3
    retry_delay: float = 1.0
    allow_failure: bool = False
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    async def execute(self, context: Any) -> Any:
        """Execute the compensation action"""
        attempt = 0
        last_error = None

        while attempt < self.retry_attempts:
            try:
                if self.timeout_seconds:
                    return await asyncio.wait_for(
                        self._run_action(context),
                        timeout=self.timeout_seconds
                    )
                else:
                    return await self._run_action(context)

            except asyncio.TimeoutError as e:
                logger.error(f"Compensation for {self.step_name} timed out")
                if not self.allow_failure:
                    raise
                return None

            except Exception as e:
                last_error = e
                attempt += 1

                if attempt >= self.retry_attempts:
                    if self.allow_failure:
                        logger.warning(f"Compensation for {self.step_name} failed but continuing: {e}")
                        return None
                    raise

                logger.warning(
                    f"Compensation for {self.step_name} failed (attempt {attempt}), "
                    f"retrying in {self.retry_delay}s: {e}"
                )
                await asyncio.sleep(self.retry_delay * attempt)

        if last_error and not self.allow_failure:
            raise last_error

    async def _run_action(self, context: Any) -> Any:
        """Run the actual compensation action"""
        if asyncio.iscoroutinefunction(self.action):
            return await self.action(context)
        else:
            return self.action(context)


class CompensationManager:
    """Manages compensation execution for sagas"""

    def __init__(self):
        self.compensation_registry: Dict[str, List[CompensationAction]] = {}
        self.execution_history: List[CompensationContext] = []
        self.hooks: Dict[str, List[Callable]] = {
            'before_compensation': [],
            'after_compensation': [],
            'on_failure': []
        }

    def register_compensation(
        self,
        saga_name: str,
        step_name: str,
        action: Callable,
        **kwargs
    ) -> None:
        """Register a compensation action for a step"""
        if saga_name not in self.compensation_registry:
            self.compensation_registry[saga_name] = []

        compensation = CompensationAction(
            step_name=step_name,
            action=action,
            **kwargs
        )

        self.compensation_registry[saga_name].append(compensation)

    async def compensate(
        self,
        step: Any,  # SagaStep type from orchestrator
        saga_context: Any,  # SagaContext from orchestrator
        comp_context: CompensationContext
    ) -> None:
        """Execute compensation for a step"""
        try:
            # Run before hooks
            await self._run_hooks('before_compensation', comp_context)

            # Execute the step's compensation
            if hasattr(step, 'compensate'):
                await step.compensate(saga_context)

            # Mark as compensated
            comp_context.mark_compensated(step.name)

            # Run after hooks
            await self._run_hooks('after_compensation', comp_context)

        except Exception as e:
            logger.error(f"Compensation failed for step {step.name}: {e}")
            comp_context.mark_failed(step.name, e)

            # Run failure hooks
            await self._run_hooks('on_failure', comp_context, e)

            if not getattr(step, 'allow_partial_success', False):
                raise

    async def execute_compensation_plan(
        self,
        context: CompensationContext,
        actions: List[CompensationAction],
        saga_context: Any
    ) -> CompensationContext:
        """Execute a complete compensation plan"""
        context.started_at = datetime.now(datetime.timezone.utc)

        try:
            if context.strategy == CompensationStrategy.SEQUENTIAL:
                await self._execute_sequential(context, actions, saga_context)
            elif context.strategy == CompensationStrategy.PARALLEL:
                await self._execute_parallel(context, actions, saga_context)
            elif context.strategy == CompensationStrategy.SELECTIVE:
                await self._execute_selective(context, actions, saga_context)
            elif context.strategy == CompensationStrategy.CASCADING:
                await self._execute_cascading(context, actions, saga_context)
            else:
                await self._execute_custom(context, actions, saga_context)

        except Exception as e:
            logger.error(f"Compensation plan execution failed: {e}")
            context.error = e

        finally:
            context.completed_at = datetime.now(datetime.timezone.utc)
            self.execution_history.append(context)

        return context

    async def _execute_sequential(
        self,
        context: CompensationContext,
        actions: List[CompensationAction],
        saga_context: Any
    ) -> None:
        """Execute compensations in sequential order"""
        # Sort by priority, then reverse order
        sorted_actions = sorted(actions, key=lambda a: (-a.priority, -actions.index(a)))

        for action in sorted_actions:
            if action.step_name not in context.completed_steps:
                logger.info(f"Skipping compensation for {action.step_name} - not executed")
                continue

            if context.is_compensated(action.step_name):
                logger.info(f"Skipping compensation for {action.step_name} - already compensated")
                continue

            try:
                logger.info(f"Executing compensation for {action.step_name}")
                await action.execute(saga_context)
                context.mark_compensated(action.step_name)

            except Exception as e:
                logger.error(f"Compensation failed for {action.step_name}: {e}")
                context.mark_failed(action.step_name, e)

                if not action.allow_failure:
                    raise

    async def _execute_parallel(
        self,
        context: CompensationContext,
        actions: List[CompensationAction],
        saga_context: Any
    ) -> None:
        """Execute all compensations in parallel"""
        tasks = []

        for action in actions:
            if action.step_name not in context.completed_steps:
                continue

            if context.is_compensated(action.step_name):
                continue

            tasks.append(self._execute_single(context, action, saga_context))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for action, result in zip(actions, results):
            if isinstance(result, Exception):
                context.mark_failed(action.step_name, result)
            else:
                context.mark_compensated(action.step_name)

    async def _execute_selective(
        self,
        context: CompensationContext,
        actions: List[CompensationAction],
        saga_context: Any
    ) -> None:
        """Execute only selected compensations"""
        # Determine which steps to compensate based on failure point
        steps_to_compensate = self._select_steps_for_compensation(context, actions)

        for action in actions:
            if action.step_name not in steps_to_compensate:
                continue

            try:
                await action.execute(saga_context)
                context.mark_compensated(action.step_name)

            except Exception as e:
                context.mark_failed(action.step_name, e)

                if not action.allow_failure:
                    raise

    async def _execute_cascading(
        self,
        context: CompensationContext,
        actions: List[CompensationAction],
        saga_context: Any
    ) -> None:
        """Execute compensations with dependency resolution"""
        compensated = set()
        action_map = {a.step_name: a for a in actions}

        async def compensate_with_deps(step_name: str) -> None:
            if step_name in compensated:
                return

            action = action_map.get(step_name)
            if not action:
                return

            # First compensate dependencies
            for dep in action.dependencies:
                if dep in context.completed_steps:
                    await compensate_with_deps(dep)

            # Then compensate this step
            if step_name in context.completed_steps:
                try:
                    await action.execute(saga_context)
                    context.mark_compensated(step_name)
                    compensated.add(step_name)

                except Exception as e:
                    context.mark_failed(step_name, e)
                    if not action.allow_failure:
                        raise

        # Start from failed step and work backwards
        if context.failed_step:
            await compensate_with_deps(context.failed_step)

        # Compensate remaining steps
        for step in reversed(context.completed_steps):
            await compensate_with_deps(step)

    async def _execute_custom(
        self,
        context: CompensationContext,
        actions: List[CompensationAction],
        saga_context: Any
    ) -> None:
        """Execute custom compensation logic"""
        # This would be overridden by specific implementations
        await self._execute_sequential(context, actions, saga_context)

    async def _execute_single(
        self,
        context: CompensationContext,
        action: CompensationAction,
        saga_context: Any
    ) -> None:
        """Execute a single compensation action"""
        try:
            await action.execute(saga_context)
            context.mark_compensated(action.step_name)

        except Exception as e:
            context.mark_failed(action.step_name, e)
            raise

    def _select_steps_for_compensation(
        self,
        context: CompensationContext,
        actions: List[CompensationAction]
    ) -> Set[str]:
        """Select which steps need compensation"""
        # Default: compensate all completed steps up to failure
        if not context.failed_step:
            return set(context.completed_steps)

        try:
            failed_index = context.completed_steps.index(context.failed_step)
            return set(context.completed_steps[:failed_index + 1])
        except ValueError:
            return set(context.completed_steps)

    async def _run_hooks(self, hook_type: str, *args) -> None:
        """Run registered hooks"""
        for hook in self.hooks.get(hook_type, []):
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(*args)
                else:
                    hook(*args)
            except Exception as e:
                logger.error(f"Hook {hook_type} failed: {e}")

    def add_hook(self, hook_type: str, hook: Callable) -> None:
        """Add a lifecycle hook"""
        if hook_type in self.hooks:
            self.hooks[hook_type].append(hook)


class CompensationBuilder:
    """Builder for creating compensation plans"""

    def __init__(self):
        self.actions: List[CompensationAction] = []
        self.strategy = CompensationStrategy.SEQUENTIAL
        self.metadata = {}

    def add_action(
        self,
        step_name: str,
        action: Callable,
        **kwargs
    ) -> 'CompensationBuilder':
        """Add a compensation action"""
        self.actions.append(
            CompensationAction(
                step_name=step_name,
                action=action,
                **kwargs
            )
        )
        return self

    def with_strategy(self, strategy: CompensationStrategy) -> 'CompensationBuilder':
        """Set compensation strategy"""
        self.strategy = strategy
        return self

    def with_metadata(self, **metadata) -> 'CompensationBuilder':
        """Add metadata"""
        self.metadata.update(metadata)
        return self

    def build(self) -> Dict[str, Any]:
        """Build the compensation plan"""
        return {
            'actions': self.actions,
            'strategy': self.strategy,
            'metadata': self.metadata
        }


# Compensation patterns and utilities
class CompensationPattern(ABC):
    """Base class for compensation patterns"""

    @abstractmethod
    async def compensate(self, context: CompensationContext, saga_context: Any) -> None:
        """Execute the compensation pattern"""
        pass


class RetryableCompensation(CompensationPattern):
    """Compensation with retry logic"""

    def __init__(
        self,
        action: Callable,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        exponential_backoff: bool = True
    ):
        self.action = action
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.exponential_backoff = exponential_backoff

    async def compensate(self, context: CompensationContext, saga_context: Any) -> None:
        """Execute with retries"""
        attempt = 0
        delay = self.retry_delay

        while attempt < self.max_retries:
            try:
                if asyncio.iscoroutinefunction(self.action):
                    await self.action(saga_context)
                else:
                    self.action(saga_context)
                return

            except Exception as e:
                attempt += 1

                if attempt >= self.max_retries:
                    raise

                logger.warning(f"Retry {attempt}/{self.max_retries} after {delay}s: {e}")
                await asyncio.sleep(delay)

                if self.exponential_backoff:
                    delay *= 2


class IdempotentCompensation(CompensationPattern):
    """Ensures compensation is idempotent"""

    def __init__(self, action: Callable, state_store: Dict[str, bool]):
        self.action = action
        self.state_store = state_store

    async def compensate(self, context: CompensationContext, saga_context: Any) -> None:
        """Execute only if not already compensated"""
        key = f"{context.saga_id}:{saga_context.get('step_name', 'unknown')}"

        if self.state_store.get(key, False):
            logger.info(f"Compensation already executed for {key}")
            return

        if asyncio.iscoroutinefunction(self.action):
            await self.action(saga_context)
        else:
            self.action(saga_context)

        self.state_store[key] = True


class ConditionalCompensation(CompensationPattern):
    """Compensation that runs based on conditions"""

    def __init__(
        self,
        action: Callable,
        condition: Callable[[CompensationContext, Any], bool]
    ):
        self.action = action
        self.condition = condition

    async def compensate(self, context: CompensationContext, saga_context: Any) -> None:
        """Execute if condition is met"""
        should_compensate = self.condition(context, saga_context)

        if asyncio.iscoroutinefunction(self.condition):
            should_compensate = await should_compensate

        if should_compensate:
            if asyncio.iscoroutinefunction(self.action):
                await self.action(saga_context)
            else:
                self.action(saga_context)
        else:
            logger.info("Skipping compensation due to condition")


class CompensationChain:
    """Chain multiple compensations together"""

    def __init__(self):
        self.compensations: List[CompensationPattern] = []

    def add(self, compensation: CompensationPattern) -> 'CompensationChain':
        """Add compensation to chain"""
        self.compensations.append(compensation)
        return self

    async def execute(self, context: CompensationContext, saga_context: Any) -> None:
        """Execute all compensations in chain"""
        for compensation in self.compensations:
            try:
                await compensation.compensate(context, saga_context)
            except Exception as e:
                logger.error(f"Compensation in chain failed: {e}")
                # Continue with next compensation
                continue