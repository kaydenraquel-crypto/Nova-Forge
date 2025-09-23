"""
Retry Patterns for Nova Forge Workflows

Implements sophisticated retry mechanisms with multiple strategies, backoff algorithms,
and failure analysis for resilient workflow execution.
"""

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Union
from collections import defaultdict

from ..workflow_models import (
    AgentTask,
    TaskResult,
    WorkflowState,
    RetryPolicy
)


logger = logging.getLogger(__name__)


class RetryStrategy(Enum):
    """Retry strategy types"""
    FIXED_DELAY = "fixed_delay"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIBONACCI_BACKOFF = "fibonacci_backoff"
    JITTERED_EXPONENTIAL = "jittered_exponential"
    CIRCUIT_BREAKER = "circuit_breaker"
    ADAPTIVE = "adaptive"


class FailureType(Enum):
    """Types of failures for retry decision making"""
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    RESOURCE_UNAVAILABLE = "resource_unavailable"
    AGENT_ERROR = "agent_error"
    VALIDATION_ERROR = "validation_error"
    SYSTEM_ERROR = "system_error"
    UNKNOWN = "unknown"


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, not allowing requests
    HALF_OPEN = "half_open" # Testing if service recovered


@dataclass
class RetryAttempt:
    """Record of a retry attempt"""
    attempt_number: int
    start_time: datetime
    end_time: Optional[datetime] = None
    success: bool = False
    error: Optional[Exception] = None
    delay_before_attempt: float = 0.0
    agent_id: Optional[str] = None
    failure_type: FailureType = FailureType.UNKNOWN


@dataclass
class RetryExecutionContext:
    """Context for retry execution"""
    task: AgentTask
    original_error: Exception
    attempts: List[RetryAttempt] = field(default_factory=list)
    total_retry_time: float = 0.0
    max_attempts: int = 3
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    base_delay: float = 1.0
    max_delay: float = 300.0
    retry_conditions: Set[str] = field(default_factory=set)
    context_data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CircuitBreakerState:
    """Circuit breaker state for failure tracking"""
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[datetime] = None
    state: CircuitState = CircuitState.CLOSED
    timeout_duration: float = 60.0  # seconds
    failure_threshold: int = 5
    recovery_threshold: int = 3


class RetryEngine:
    """
    Advanced retry engine with multiple strategies and failure analysis.

    Features:
    - Multiple retry strategies with configurable parameters
    - Circuit breaker pattern for failure isolation
    - Adaptive retry based on historical performance
    - Comprehensive failure analysis and classification
    - Jittered delays to prevent thundering herd
    """

    def __init__(self):
        # Retry execution tracking
        self._active_retries: Dict[str, RetryExecutionContext] = {}
        self._retry_history: List[RetryExecutionContext] = []

        # Circuit breaker tracking
        self._circuit_breakers: Dict[str, CircuitBreakerState] = {}

        # Performance metrics
        self._success_rates: Dict[str, float] = defaultdict(lambda: 1.0)
        self._average_delays: Dict[str, float] = defaultdict(lambda: 1.0)

        # Configuration
        self._global_retry_policy = RetryPolicy()

    async def execute_with_retry(
        self,
        task: AgentTask,
        agent_coordinator,
        workflow_state: WorkflowState,
        retry_policy: Optional[RetryPolicy] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> TaskResult:
        """Execute task with retry logic"""

        policy = retry_policy or self._global_retry_policy
        task_key = f"{task.id}_{task.task_type.value}"

        # Create retry context
        retry_context = RetryExecutionContext(
            task=task,
            original_error=Exception("Initial execution"),
            max_attempts=policy.max_attempts,
            strategy=RetryStrategy(policy.backoff_strategy),
            base_delay=policy.base_delay_seconds,
            max_delay=policy.max_delay_seconds,
            retry_conditions=set(policy.retry_conditions),
            context_data=context or {}
        )

        self._active_retries[task.id] = retry_context

        try:
            # Check circuit breaker
            if not await self._check_circuit_breaker(task_key):
                raise Exception(f"Circuit breaker open for task type {task.task_type.value}")

            # Execute with retry logic
            result = await self._execute_with_retry_logic(
                retry_context,
                agent_coordinator,
                workflow_state
            )

            # Record success
            await self._record_success(task_key)

            return result

        except Exception as e:
            # Record failure
            await self._record_failure(task_key, e)
            raise

        finally:
            # Cleanup and archive
            if task.id in self._active_retries:
                self._retry_history.append(self._active_retries[task.id])
                del self._active_retries[task.id]

    async def _execute_with_retry_logic(
        self,
        retry_context: RetryExecutionContext,
        agent_coordinator,
        workflow_state: WorkflowState
    ) -> TaskResult:
        """Execute task with retry logic"""

        task = retry_context.task
        last_error = None

        for attempt_num in range(retry_context.max_attempts):
            # Create attempt record
            attempt = RetryAttempt(
                attempt_number=attempt_num + 1,
                start_time=datetime.now(datetime.timezone.utc)
            )

            # Calculate delay before attempt (except first attempt)
            if attempt_num > 0:
                delay = await self._calculate_retry_delay(
                    retry_context,
                    attempt_num
                )
                attempt.delay_before_attempt = delay

                logger.info(f"Retrying task {task.id} after {delay:.2f}s delay (attempt {attempt_num + 1}/{retry_context.max_attempts})")
                await asyncio.sleep(delay)

            try:
                # Assign agent (may be different for each attempt)
                agent_id = await agent_coordinator.assign_agent(task)
                if not agent_id:
                    raise Exception(f"No available agent for task {task.id}")

                attempt.agent_id = agent_id

                # Execute task
                result = await agent_coordinator.execute_task(
                    agent_id,
                    task,
                    workflow_state
                )

                # Success!
                attempt.end_time = datetime.now(datetime.timezone.utc)
                attempt.success = True
                retry_context.attempts.append(attempt)

                logger.info(f"Task {task.id} succeeded on attempt {attempt_num + 1}")
                return result

            except Exception as e:
                # Record attempt failure
                attempt.end_time = datetime.now(datetime.timezone.utc)
                attempt.success = False
                attempt.error = e
                attempt.failure_type = self._classify_failure(e)

                retry_context.attempts.append(attempt)
                last_error = e

                logger.warning(f"Task {task.id} failed on attempt {attempt_num + 1}: {e}")

                # Check if error is retryable
                if not await self._is_retryable_error(e, retry_context):
                    logger.info(f"Error for task {task.id} is not retryable, stopping attempts")
                    break

                # Check if we should continue retrying
                if attempt_num + 1 >= retry_context.max_attempts:
                    logger.error(f"Task {task.id} failed after {retry_context.max_attempts} attempts")
                    break

        # All attempts failed
        raise last_error or Exception("Task failed after all retry attempts")

    async def _calculate_retry_delay(
        self,
        retry_context: RetryExecutionContext,
        attempt_num: int
    ) -> float:
        """Calculate delay before next retry attempt"""

        strategy = retry_context.strategy
        base_delay = retry_context.base_delay
        max_delay = retry_context.max_delay

        if strategy == RetryStrategy.FIXED_DELAY:
            delay = base_delay

        elif strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = base_delay * (2 ** (attempt_num - 1))

        elif strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = base_delay * attempt_num

        elif strategy == RetryStrategy.FIBONACCI_BACKOFF:
            fib_num = self._fibonacci(attempt_num + 1)
            delay = base_delay * fib_num

        elif strategy == RetryStrategy.JITTERED_EXPONENTIAL:
            exponential_delay = base_delay * (2 ** (attempt_num - 1))
            jitter = random.uniform(0.0, exponential_delay * 0.1)
            delay = exponential_delay + jitter

        elif strategy == RetryStrategy.ADAPTIVE:
            # Adaptive delay based on historical performance
            task_key = f"{retry_context.task.id}_{retry_context.task.task_type.value}"
            historical_delay = self._average_delays.get(task_key, base_delay)
            success_rate = self._success_rates.get(task_key, 1.0)

            # Increase delay if success rate is low
            delay = historical_delay * (2.0 - success_rate)

        else:
            delay = base_delay

        # Apply maximum delay cap
        return min(delay, max_delay)

    def _fibonacci(self, n: int) -> int:
        """Calculate nth Fibonacci number"""
        if n <= 1:
            return n
        a, b = 0, 1
        for _ in range(2, n + 1):
            a, b = b, a + b
        return b

    def _classify_failure(self, error: Exception) -> FailureType:
        """Classify failure type for retry decision making"""

        error_msg = str(error).lower()

        if "timeout" in error_msg or isinstance(error, asyncio.TimeoutError):
            return FailureType.TIMEOUT
        elif "network" in error_msg or "connection" in error_msg:
            return FailureType.NETWORK_ERROR
        elif "resource" in error_msg or "unavailable" in error_msg:
            return FailureType.RESOURCE_UNAVAILABLE
        elif "agent" in error_msg:
            return FailureType.AGENT_ERROR
        elif "validation" in error_msg or "invalid" in error_msg:
            return FailureType.VALIDATION_ERROR
        else:
            return FailureType.SYSTEM_ERROR

    async def _is_retryable_error(
        self,
        error: Exception,
        retry_context: RetryExecutionContext
    ) -> bool:
        """Determine if error is retryable"""

        failure_type = self._classify_failure(error)

        # Check specific retry conditions
        if retry_context.retry_conditions:
            error_msg = str(error).lower()
            for condition in retry_context.retry_conditions:
                if condition.lower() in error_msg:
                    return True
            return False

        # Default retryable failure types
        retryable_types = {
            FailureType.TIMEOUT,
            FailureType.NETWORK_ERROR,
            FailureType.RESOURCE_UNAVAILABLE,
            FailureType.AGENT_ERROR,
            FailureType.SYSTEM_ERROR
        }

        return failure_type in retryable_types

    async def _check_circuit_breaker(self, circuit_key: str) -> bool:
        """Check circuit breaker state"""

        if circuit_key not in self._circuit_breakers:
            self._circuit_breakers[circuit_key] = CircuitBreakerState()

        breaker = self._circuit_breakers[circuit_key]
        current_time = datetime.now(datetime.timezone.utc)

        if breaker.state == CircuitState.CLOSED:
            # Normal operation
            return True

        elif breaker.state == CircuitState.OPEN:
            # Check if timeout period has passed
            if (breaker.last_failure_time and
                (current_time - breaker.last_failure_time).total_seconds() > breaker.timeout_duration):
                # Move to half-open state
                breaker.state = CircuitState.HALF_OPEN
                breaker.success_count = 0
                logger.info(f"Circuit breaker {circuit_key} moved to HALF_OPEN")
                return True
            return False

        elif breaker.state == CircuitState.HALF_OPEN:
            # Allow limited requests to test recovery
            return True

        return False

    async def _record_success(self, circuit_key: str) -> None:
        """Record successful execution"""

        if circuit_key in self._circuit_breakers:
            breaker = self._circuit_breakers[circuit_key]

            if breaker.state == CircuitState.HALF_OPEN:
                breaker.success_count += 1
                if breaker.success_count >= breaker.recovery_threshold:
                    # Recovery confirmed, close circuit
                    breaker.state = CircuitState.CLOSED
                    breaker.failure_count = 0
                    logger.info(f"Circuit breaker {circuit_key} recovered and CLOSED")

            elif breaker.state == CircuitState.CLOSED:
                # Reset failure count on success
                breaker.failure_count = max(0, breaker.failure_count - 1)

        # Update success rate
        current_rate = self._success_rates[circuit_key]
        self._success_rates[circuit_key] = min(1.0, current_rate + 0.1)

    async def _record_failure(self, circuit_key: str, error: Exception) -> None:
        """Record failed execution"""

        if circuit_key not in self._circuit_breakers:
            self._circuit_breakers[circuit_key] = CircuitBreakerState()

        breaker = self._circuit_breakers[circuit_key]
        breaker.failure_count += 1
        breaker.last_failure_time = datetime.now(datetime.timezone.utc)

        # Check if we should open the circuit
        if (breaker.state == CircuitState.CLOSED and
            breaker.failure_count >= breaker.failure_threshold):
            breaker.state = CircuitState.OPEN
            logger.warning(f"Circuit breaker {circuit_key} OPENED due to {breaker.failure_count} failures")

        elif breaker.state == CircuitState.HALF_OPEN:
            # Failure during recovery, go back to open
            breaker.state = CircuitState.OPEN
            logger.warning(f"Circuit breaker {circuit_key} back to OPEN due to failure during recovery")

        # Update success rate
        current_rate = self._success_rates[circuit_key]
        self._success_rates[circuit_key] = max(0.0, current_rate - 0.1)

    def get_retry_statistics(self) -> Dict[str, Any]:
        """Get retry execution statistics"""

        total_retries = len(self._retry_history)
        successful_retries = len([r for r in self._retry_history if any(a.success for a in r.attempts)])

        # Calculate average retry counts
        avg_retry_count = 0.0
        if self._retry_history:
            avg_retry_count = sum(len(r.attempts) for r in self._retry_history) / len(self._retry_history)

        # Circuit breaker states
        circuit_states = {}
        for key, breaker in self._circuit_breakers.items():
            circuit_states[key] = {
                "state": breaker.state.value,
                "failure_count": breaker.failure_count,
                "success_count": breaker.success_count
            }

        return {
            "total_retry_executions": total_retries,
            "successful_retries": successful_retries,
            "retry_success_rate": (successful_retries / total_retries * 100) if total_retries > 0 else 0,
            "average_retry_count": avg_retry_count,
            "active_retries": len(self._active_retries),
            "circuit_breakers": circuit_states,
            "success_rates": dict(self._success_rates)
        }

    def configure_circuit_breaker(
        self,
        circuit_key: str,
        failure_threshold: int = 5,
        timeout_duration: float = 60.0,
        recovery_threshold: int = 3
    ) -> None:
        """Configure circuit breaker parameters"""

        if circuit_key not in self._circuit_breakers:
            self._circuit_breakers[circuit_key] = CircuitBreakerState()

        breaker = self._circuit_breakers[circuit_key]
        breaker.failure_threshold = failure_threshold
        breaker.timeout_duration = timeout_duration
        breaker.recovery_threshold = recovery_threshold

        logger.info(f"Configured circuit breaker {circuit_key}: threshold={failure_threshold}, timeout={timeout_duration}s")

    def reset_circuit_breaker(self, circuit_key: str) -> bool:
        """Manually reset circuit breaker"""

        if circuit_key in self._circuit_breakers:
            breaker = self._circuit_breakers[circuit_key]
            breaker.state = CircuitState.CLOSED
            breaker.failure_count = 0
            breaker.success_count = 0
            breaker.last_failure_time = None

            logger.info(f"Circuit breaker {circuit_key} manually reset")
            return True

        return False

    def get_circuit_breaker_status(self, circuit_key: str) -> Optional[Dict[str, Any]]:
        """Get circuit breaker status"""

        if circuit_key not in self._circuit_breakers:
            return None

        breaker = self._circuit_breakers[circuit_key]

        return {
            "state": breaker.state.value,
            "failure_count": breaker.failure_count,
            "success_count": breaker.success_count,
            "last_failure_time": breaker.last_failure_time.isoformat() if breaker.last_failure_time else None,
            "failure_threshold": breaker.failure_threshold,
            "timeout_duration": breaker.timeout_duration,
            "recovery_threshold": breaker.recovery_threshold
        }


# Utility functions for retry patterns

def create_retry_policy(
    max_attempts: int = 3,
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF,
    base_delay: float = 1.0,
    max_delay: float = 300.0,
    retry_conditions: Optional[List[str]] = None
) -> RetryPolicy:
    """Create a retry policy configuration"""

    return RetryPolicy(
        max_attempts=max_attempts,
        backoff_strategy=strategy.value,
        base_delay_seconds=base_delay,
        max_delay_seconds=max_delay,
        retry_conditions=retry_conditions or ["timeout", "network", "resource"]
    )


def create_aggressive_retry_policy() -> RetryPolicy:
    """Create aggressive retry policy for critical tasks"""

    return RetryPolicy(
        max_attempts=5,
        backoff_strategy=RetryStrategy.JITTERED_EXPONENTIAL.value,
        base_delay_seconds=0.5,
        max_delay_seconds=60.0,
        retry_conditions=["timeout", "network", "resource", "agent", "system"]
    )


def create_conservative_retry_policy() -> RetryPolicy:
    """Create conservative retry policy for stable tasks"""

    return RetryPolicy(
        max_attempts=2,
        backoff_strategy=RetryStrategy.FIXED_DELAY.value,
        base_delay_seconds=5.0,
        max_delay_seconds=30.0,
        retry_conditions=["timeout", "network"]
    )


async def execute_with_simple_retry(
    task: AgentTask,
    agent_coordinator,
    workflow_state: WorkflowState,
    max_attempts: int = 3,
    delay_seconds: float = 1.0
) -> TaskResult:
    """Simple retry execution without advanced features"""

    last_error = None

    for attempt in range(max_attempts):
        try:
            if attempt > 0:
                logger.info(f"Retrying task {task.id} (attempt {attempt + 1}/{max_attempts})")
                await asyncio.sleep(delay_seconds)

            # Assign agent
            agent_id = await agent_coordinator.assign_agent(task)
            if not agent_id:
                raise Exception(f"No available agent for task {task.id}")

            # Execute task
            result = await agent_coordinator.execute_task(agent_id, task, workflow_state)
            return result

        except Exception as e:
            last_error = e
            logger.warning(f"Task {task.id} failed on attempt {attempt + 1}: {e}")

    # All attempts failed
    raise last_error or Exception("Task failed after all retry attempts")


class BulkRetryManager:
    """Manager for bulk retry operations across multiple tasks"""

    def __init__(self, retry_engine: RetryEngine):
        self.retry_engine = retry_engine
        self._bulk_operations: Dict[str, List[AgentTask]] = {}

    async def retry_failed_tasks(
        self,
        failed_tasks: List[AgentTask],
        agent_coordinator,
        workflow_state: WorkflowState,
        retry_policy: Optional[RetryPolicy] = None
    ) -> Dict[str, Union[TaskResult, Exception]]:
        """Retry multiple failed tasks"""

        results = {}

        # Execute retries in parallel with limited concurrency
        semaphore = asyncio.Semaphore(5)  # Max 5 concurrent retries

        async def retry_single_task(task: AgentTask):
            async with semaphore:
                try:
                    result = await self.retry_engine.execute_with_retry(
                        task,
                        agent_coordinator,
                        workflow_state,
                        retry_policy
                    )
                    return task.id, result
                except Exception as e:
                    return task.id, e

        # Execute all retries
        retry_tasks = [retry_single_task(task) for task in failed_tasks]
        retry_results = await asyncio.gather(*retry_tasks, return_exceptions=True)

        # Process results
        for result in retry_results:
            if isinstance(result, tuple):
                task_id, task_result = result
                results[task_id] = task_result
            else:
                logger.error(f"Unexpected retry result: {result}")

        return results