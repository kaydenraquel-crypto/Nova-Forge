"""Intelligent retry service with context-aware strategies."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import asdict
from uuid import uuid4
import statistics
from collections import defaultdict

from sqlalchemy.orm import Session

from ..models.circuit_breaker_models import (
    RetryExecutionModel,
    RetryStrategy,
    RetryConfig,
    FailureContext,
    FailureType,
    RetryMetrics,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.reliability.retry")


class RetryExhaustedException(Exception):
    """Exception raised when all retry attempts are exhausted."""
    def __init__(self, message: str, execution_id: str, attempts: List[Dict[str, Any]]):
        super().__init__(message)
        self.execution_id = execution_id
        self.attempts = attempts


class RetryBudgetExceededException(Exception):
    """Exception raised when retry budget is exceeded."""
    def __init__(self, message: str, current_budget: float, required_budget: float):
        super().__init__(message)
        self.current_budget = current_budget
        self.required_budget = required_budget


class ContextAwareRetryEngine:
    """Context-aware retry engine with intelligent strategies."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.retry_budgets: Dict[str, float] = defaultdict(lambda: 100.0)  # Per service budget
        self.budget_refill_rate = 1.0  # Budget refill per second
        self.last_budget_update: Dict[str, datetime] = {}

    async def execute_with_retry(
        self,
        func: Callable,
        service_name: str,
        operation_name: str,
        *args,
        config: Optional[RetryConfig] = None,
        correlation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Any:
        """Execute a function with intelligent retry logic."""
        if config is None:
            config = RetryConfig()

        execution_id = str(uuid4())
        if correlation_id is None:
            correlation_id = execution_id

        # Check retry budget
        await self._update_retry_budget(service_name)
        if not await self._check_retry_budget(service_name, config.max_attempts):
            raise RetryBudgetExceededException(
                f"Insufficient retry budget for {service_name}",
                self.retry_budgets[service_name],
                config.max_attempts
            )

        # Create retry execution record
        await self._create_execution_record(execution_id, service_name, operation_name, config, correlation_id)

        attempts = []
        last_error = None

        for attempt in range(1, config.max_attempts + 1):
            start_time = time.time()

            try:
                # Execute the function
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)

                # Record successful attempt
                attempt_data = {
                    "attempt": attempt,
                    "success": True,
                    "duration_ms": (time.time() - start_time) * 1000,
                    "timestamp": datetime.now(UTC).isoformat()
                }
                attempts.append(attempt_data)

                # Update execution record with success
                await self._complete_execution_record(execution_id, True, None, attempts, time.time() - start_time)

                logger.info(f"Retry execution {execution_id} succeeded on attempt {attempt}")
                return result

            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                failure_context = FailureContext(
                    failure_type=self._classify_error(e),
                    error_message=str(e),
                    timestamp=datetime.now(UTC),
                    duration_ms=duration_ms,
                    retry_count=attempt,
                    correlation_id=correlation_id
                )

                # Record failed attempt
                attempt_data = {
                    "attempt": attempt,
                    "success": False,
                    "error_type": failure_context.failure_type.value,
                    "error_message": failure_context.error_message,
                    "duration_ms": duration_ms,
                    "timestamp": failure_context.timestamp.isoformat()
                }
                attempts.append(attempt_data)

                last_error = e

                # Check if error is retryable
                if not self._is_retryable_error(failure_context.failure_type, config):
                    logger.info(f"Non-retryable error in execution {execution_id}: {failure_context.error_message}")
                    break

                # Check if we have more attempts
                if attempt >= config.max_attempts:
                    logger.warning(f"Retry execution {execution_id} exhausted all {config.max_attempts} attempts")
                    break

                # Calculate delay with intelligent adjustment
                delay = await self._calculate_delay(config, attempt, failure_context, context)

                # Consume retry budget
                await self._consume_retry_budget(service_name, 1.0)

                logger.info(f"Retry execution {execution_id} attempt {attempt} failed, retrying in {delay:.2f}s")

                # Wait before next attempt
                await asyncio.sleep(delay)

        # All attempts failed
        await self._complete_execution_record(execution_id, False, str(last_error), attempts, time.time() - start_time)

        raise RetryExhaustedException(
            f"Retry execution failed after {config.max_attempts} attempts: {str(last_error)}",
            execution_id,
            attempts
        )

    async def _calculate_delay(
        self,
        config: RetryConfig,
        attempt: int,
        failure_context: FailureContext,
        context: Optional[Dict[str, Any]]
    ) -> float:
        """Calculate intelligent delay based on strategy and context."""
        base_delay = config.base_delay_ms / 1000.0  # Convert to seconds

        if config.strategy == RetryStrategy.FIXED_DELAY:
            delay = base_delay

        elif config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = base_delay * (config.backoff_multiplier ** (attempt - 1))

        elif config.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = base_delay * attempt

        elif config.strategy == RetryStrategy.FIBONACCI_BACKOFF:
            delay = base_delay * self._fibonacci(attempt)

        else:  # CUSTOM or default to exponential
            delay = base_delay * (config.backoff_multiplier ** (attempt - 1))

        # Apply context-aware adjustments
        delay = await self._apply_context_adjustments(delay, failure_context, context)

        # Apply jitter if enabled
        if config.jitter:
            delay = delay * (0.5 + random.random() * 0.5)  # 50-100% of calculated delay

        # Ensure delay doesn't exceed maximum
        max_delay = config.max_delay_ms / 1000.0
        delay = min(delay, max_delay)

        return delay

    async def _apply_context_adjustments(
        self,
        base_delay: float,
        failure_context: FailureContext,
        context: Optional[Dict[str, Any]]
    ) -> float:
        """Apply intelligent adjustments based on failure context."""
        delay = base_delay

        # Adjust based on failure type
        if failure_context.failure_type == FailureType.RATE_LIMIT_ERROR:
            # Longer delay for rate limiting
            delay *= 2.0
        elif failure_context.failure_type == FailureType.TIMEOUT:
            # Shorter delay for timeouts (might be transient)
            delay *= 0.7
        elif failure_context.failure_type == FailureType.CONNECTION_ERROR:
            # Moderate delay for connection issues
            delay *= 1.5
        elif failure_context.failure_type == FailureType.RESOURCE_EXHAUSTION:
            # Longer delay for resource exhaustion
            delay *= 3.0

        # Adjust based on system load (if available in context)
        if context and 'system_load' in context:
            system_load = context['system_load']
            if system_load > 0.8:  # High load
                delay *= 2.0
            elif system_load > 0.6:  # Medium load
                delay *= 1.5

        # Adjust based on time of day (if configured)
        if context and 'time_sensitive' in context:
            current_hour = datetime.now(UTC).hour
            if 9 <= current_hour <= 17:  # Business hours
                delay *= 0.8  # Faster retry during business hours
            else:
                delay *= 1.2  # Slower retry during off-hours

        return delay

    def _fibonacci(self, n: int) -> int:
        """Calculate Fibonacci number for backoff."""
        if n <= 1:
            return 1
        elif n == 2:
            return 2

        a, b = 1, 2
        for _ in range(3, n + 1):
            a, b = b, a + b
        return b

    def _is_retryable_error(self, failure_type: FailureType, config: RetryConfig) -> bool:
        """Check if an error type is retryable based on configuration."""
        return failure_type in config.retryable_errors

    def _classify_error(self, error: Exception) -> FailureType:
        """Classify an error into a failure type."""
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if 'timeout' in error_str or 'timeout' in error_type:
            return FailureType.TIMEOUT
        elif 'connection' in error_str or 'connection' in error_type:
            return FailureType.CONNECTION_ERROR
        elif 'http' in error_str or hasattr(error, 'status_code'):
            return FailureType.HTTP_ERROR
        elif 'auth' in error_str or 'unauthorized' in error_str:
            return FailureType.AUTHENTICATION_ERROR
        elif 'rate' in error_str or 'limit' in error_str:
            return FailureType.RATE_LIMIT_ERROR
        elif 'validation' in error_str or 'invalid' in error_str:
            return FailureType.VALIDATION_ERROR
        elif 'resource' in error_str or 'memory' in error_str or 'disk' in error_str:
            return FailureType.RESOURCE_EXHAUSTION
        else:
            return FailureType.INTERNAL_ERROR

    async def _update_retry_budget(self, service_name: str) -> None:
        """Update retry budget for a service (budget refills over time)."""
        current_time = datetime.now(UTC)
        last_update = self.last_budget_update.get(service_name, current_time)

        # Calculate time elapsed and refill budget
        time_elapsed = (current_time - last_update).total_seconds()
        budget_increase = time_elapsed * self.budget_refill_rate

        self.retry_budgets[service_name] = min(
            100.0,  # Maximum budget
            self.retry_budgets[service_name] + budget_increase
        )

        self.last_budget_update[service_name] = current_time

    async def _check_retry_budget(self, service_name: str, required_budget: float) -> bool:
        """Check if service has sufficient retry budget."""
        return self.retry_budgets[service_name] >= required_budget

    async def _consume_retry_budget(self, service_name: str, amount: float) -> None:
        """Consume retry budget for a service."""
        self.retry_budgets[service_name] = max(0, self.retry_budgets[service_name] - amount)

    async def _create_execution_record(
        self,
        execution_id: str,
        service_name: str,
        operation_name: str,
        config: RetryConfig,
        correlation_id: str
    ) -> None:
        """Create retry execution record in database."""
        with self.session_manager.get_session() as session:
            execution = RetryExecutionModel(
                execution_id=execution_id,
                correlation_id=correlation_id,
                service_name=service_name,
                operation_name=operation_name,
                retry_config=asdict(config),
                max_attempts=config.max_attempts
            )
            session.add(execution)
            session.commit()

    async def _complete_execution_record(
        self,
        execution_id: str,
        success: bool,
        final_error: Optional[str],
        attempts: List[Dict[str, Any]],
        total_duration: float
    ) -> None:
        """Complete retry execution record."""
        with self.session_manager.get_session() as session:
            execution = session.query(RetryExecutionModel).filter(
                RetryExecutionModel.execution_id == execution_id
            ).first()

            if execution:
                execution.success = success
                execution.final_error = final_error
                execution.attempts = attempts
                execution.total_duration_ms = total_duration * 1000
                execution.completed_at = datetime.now(UTC)
                execution.current_attempt = len(attempts)
                session.commit()

    async def get_retry_metrics(
        self,
        service_name: Optional[str] = None,
        operation_name: Optional[str] = None,
        days: int = 7
    ) -> List[RetryMetrics]:
        """Get retry metrics for analysis."""
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        with self.session_manager.get_session() as session:
            query = session.query(RetryExecutionModel).filter(
                RetryExecutionModel.completed_at >= start_date,
                RetryExecutionModel.completed_at <= end_date
            )

            if service_name:
                query = query.filter(RetryExecutionModel.service_name == service_name)
            if operation_name:
                query = query.filter(RetryExecutionModel.operation_name == operation_name)

            executions = query.all()

            # Group by service and operation
            metrics_by_service_op = defaultdict(list)
            for execution in executions:
                key = (execution.service_name, execution.operation_name)
                metrics_by_service_op[key].append(execution)

            metrics_list = []
            for (svc_name, op_name), exec_list in metrics_by_service_op.items():
                total_executions = len(exec_list)
                successful_executions = len([e for e in exec_list if e.success])
                failed_executions = total_executions - successful_executions

                success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0

                # Calculate average attempts
                attempt_counts = [e.current_attempt for e in exec_list if e.current_attempt]
                average_attempts = statistics.mean(attempt_counts) if attempt_counts else 0

                # Calculate average duration
                durations = [e.total_duration_ms for e in exec_list if e.total_duration_ms]
                average_duration_ms = statistics.mean(durations) if durations else 0

                # Analyze common failure types
                failure_types = defaultdict(int)
                for execution in exec_list:
                    if not execution.success and execution.attempts:
                        for attempt in execution.attempts:
                            if not attempt.get('success', False):
                                error_type = attempt.get('error_type', 'unknown')
                                failure_types[error_type] += 1

                common_failure_types = sorted(
                    [(FailureType(ft), count) for ft, count in failure_types.items()],
                    key=lambda x: x[1],
                    reverse=True
                )[:5]

                metrics_list.append(RetryMetrics(
                    service_name=svc_name,
                    operation_name=op_name,
                    total_executions=total_executions,
                    successful_executions=successful_executions,
                    failed_executions=failed_executions,
                    success_rate=success_rate,
                    average_attempts=average_attempts,
                    average_duration_ms=average_duration_ms,
                    common_failure_types=common_failure_types
                ))

            return metrics_list

    async def get_retry_budget_status(self) -> Dict[str, Dict[str, Any]]:
        """Get current retry budget status for all services."""
        budget_status = {}

        for service_name in self.retry_budgets:
            await self._update_retry_budget(service_name)
            budget_status[service_name] = {
                "current_budget": self.retry_budgets[service_name],
                "max_budget": 100.0,
                "utilization_percentage": (100.0 - self.retry_budgets[service_name]),
                "last_updated": self.last_budget_update.get(service_name, datetime.now(UTC)).isoformat(),
                "refill_rate": self.budget_refill_rate
            }

        return budget_status

    async def adjust_retry_budget(self, service_name: str, new_budget: float) -> None:
        """Manually adjust retry budget for a service."""
        self.retry_budgets[service_name] = max(0, min(100.0, new_budget))
        self.last_budget_update[service_name] = datetime.now(UTC)
        logger.info(f"Adjusted retry budget for {service_name} to {new_budget}")

    async def set_budget_refill_rate(self, rate: float) -> None:
        """Set the budget refill rate (budget points per second)."""
        self.budget_refill_rate = max(0.1, min(10.0, rate))
        logger.info(f"Set retry budget refill rate to {self.budget_refill_rate}")


class IntelligentRetryService:
    """Service for managing intelligent retry operations."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.retry_engine = ContextAwareRetryEngine(session_manager)
        self.default_configs: Dict[str, RetryConfig] = {}

    def set_default_config(self, service_name: str, config: RetryConfig) -> None:
        """Set default retry configuration for a service."""
        self.default_configs[service_name] = config

    async def execute_with_retry(
        self,
        func: Callable,
        service_name: str,
        operation_name: str,
        *args,
        config: Optional[RetryConfig] = None,
        correlation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Any:
        """Execute function with intelligent retry."""
        if config is None:
            config = self.default_configs.get(service_name, RetryConfig())

        return await self.retry_engine.execute_with_retry(
            func, service_name, operation_name, *args,
            config=config,
            correlation_id=correlation_id,
            context=context,
            **kwargs
        )

    async def get_service_metrics(self, service_name: str, days: int = 7) -> List[RetryMetrics]:
        """Get retry metrics for a specific service."""
        return await self.retry_engine.get_retry_metrics(service_name=service_name, days=days)

    async def get_all_metrics(self, days: int = 7) -> List[RetryMetrics]:
        """Get retry metrics for all services."""
        return await self.retry_engine.get_retry_metrics(days=days)

    async def get_budget_status(self) -> Dict[str, Dict[str, Any]]:
        """Get retry budget status for all services."""
        return await self.retry_engine.get_retry_budget_status()

    async def adjust_service_budget(self, service_name: str, budget: float) -> None:
        """Adjust retry budget for a specific service."""
        await self.retry_engine.adjust_retry_budget(service_name, budget)

    async def configure_budget_refill_rate(self, rate: float) -> None:
        """Configure the global budget refill rate."""
        await self.retry_engine.set_budget_refill_rate(rate)