"""Adaptive circuit breaker service with intelligent failure detection."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import asdict
from uuid import uuid4
import statistics
from collections import defaultdict, deque

from sqlalchemy.orm import Session

from ..models.circuit_breaker_models import (
    CircuitBreakerModel,
    CircuitBreakerState,
    CircuitBreakerConfig,
    CircuitBreakerMetrics,
    FailureContext,
    FailureType,
    ReliabilityScore,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.reliability.circuit_breaker")


class CircuitBreakerException(Exception):
    """Exception raised when circuit breaker is open."""
    def __init__(self, message: str, breaker_id: str, state: CircuitBreakerState):
        super().__init__(message)
        self.breaker_id = breaker_id
        self.state = state


class AdaptiveCircuitBreaker:
    """Adaptive circuit breaker with intelligent failure detection."""

    def __init__(
        self,
        breaker_id: str,
        service_name: str,
        operation_name: str,
        config: CircuitBreakerConfig,
        session_manager: ForgeSessionManager
    ):
        self.breaker_id = breaker_id
        self.service_name = service_name
        self.operation_name = operation_name
        self.config = config
        self.session_manager = session_manager

        # In-memory state for performance
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.state_changed_at = datetime.now(UTC)

        # Sliding window for adaptive behavior
        self.request_window = deque(maxlen=100)  # Last 100 requests
        self.response_times = deque(maxlen=50)   # Last 50 response times

        # Callbacks
        self.state_change_callbacks: List[Callable] = []
        self.failure_callbacks: List[Callable] = []

        # Load state from database
        asyncio.create_task(self._load_state())

    async def _load_state(self) -> None:
        """Load circuit breaker state from database."""
        with self.session_manager.get_session() as session:
            breaker = session.query(CircuitBreakerModel).filter(
                CircuitBreakerModel.breaker_id == self.breaker_id
            ).first()

            if breaker:
                self.state = CircuitBreakerState(breaker.state)
                self.failure_count = breaker.failure_count
                self.success_count = breaker.success_count
                self.last_failure_time = breaker.last_failure_time
                self.state_changed_at = breaker.state_changed_at

                logger.info(f"Loaded circuit breaker {self.breaker_id} state: {self.state}")
            else:
                # Create new circuit breaker record
                await self._persist_state()

    async def _persist_state(self) -> None:
        """Persist circuit breaker state to database."""
        with self.session_manager.get_session() as session:
            breaker = session.query(CircuitBreakerModel).filter(
                CircuitBreakerModel.breaker_id == self.breaker_id
            ).first()

            if breaker:
                breaker.state = self.state.value
                breaker.failure_count = self.failure_count
                breaker.success_count = self.success_count
                breaker.last_failure_time = self.last_failure_time
                breaker.state_changed_at = self.state_changed_at
                breaker.updated_at = datetime.now(UTC)
            else:
                breaker = CircuitBreakerModel(
                    breaker_id=self.breaker_id,
                    service_name=self.service_name,
                    operation_name=self.operation_name,
                    state=self.state.value,
                    failure_count=self.failure_count,
                    success_count=self.success_count,
                    last_failure_time=self.last_failure_time,
                    state_changed_at=self.state_changed_at,
                    config=asdict(self.config)
                )
                session.add(breaker)

            session.commit()

    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute a function call with circuit breaker protection."""
        # Check if circuit is open
        if self.state == CircuitBreakerState.OPEN:
            if await self._should_attempt_reset():
                await self._transition_to_half_open()
            else:
                raise CircuitBreakerException(
                    f"Circuit breaker {self.breaker_id} is OPEN",
                    self.breaker_id,
                    self.state
                )

        # Check if we're in half-open state and have enough successes
        if self.state == CircuitBreakerState.HALF_OPEN and self.success_count >= self.config.success_threshold:
            await self._transition_to_closed()

        start_time = time.time()
        try:
            # Execute the function with timeout
            if asyncio.iscoroutinefunction(func):
                result = await asyncio.wait_for(
                    func(*args, **kwargs),
                    timeout=self.config.timeout_ms / 1000
                )
            else:
                result = func(*args, **kwargs)

            # Record success
            await self._record_success(time.time() - start_time)
            return result

        except asyncio.TimeoutError:
            failure_context = FailureContext(
                failure_type=FailureType.TIMEOUT,
                error_message=f"Operation timed out after {self.config.timeout_ms}ms",
                timestamp=datetime.now(UTC),
                duration_ms=(time.time() - start_time) * 1000
            )
            await self._record_failure(failure_context)
            raise

        except Exception as e:
            failure_context = FailureContext(
                failure_type=self._classify_error(e),
                error_message=str(e),
                timestamp=datetime.now(UTC),
                duration_ms=(time.time() - start_time) * 1000
            )
            await self._record_failure(failure_context)
            raise

    async def _record_success(self, response_time: float) -> None:
        """Record a successful call."""
        self.success_count += 1
        self.response_times.append(response_time)
        self.request_window.append(('success', datetime.now(UTC), response_time))

        # Update database statistics
        await self._update_statistics(success=True, response_time=response_time)

        logger.debug(f"Circuit breaker {self.breaker_id} recorded success. Count: {self.success_count}")

    async def _record_failure(self, failure_context: FailureContext) -> None:
        """Record a failure and potentially change circuit state."""
        # Only count monitored errors
        if failure_context.failure_type not in self.config.monitored_errors:
            logger.debug(f"Ignoring unmonitored error type: {failure_context.failure_type}")
            return

        self.failure_count += 1
        self.last_failure_time = failure_context.timestamp
        self.request_window.append(('failure', failure_context.timestamp, failure_context.duration_ms))

        # Update database statistics
        await self._update_statistics(success=False, response_time=failure_context.duration_ms)

        # Trigger failure callbacks
        for callback in self.failure_callbacks:
            try:
                await callback(self.breaker_id, failure_context)
            except Exception as e:
                logger.error(f"Failure callback error: {e}")

        # Check if we should open the circuit
        if await self._should_open_circuit():
            await self._transition_to_open()

        logger.warning(f"Circuit breaker {self.breaker_id} recorded failure: {failure_context.error_message}")

    async def _should_open_circuit(self) -> bool:
        """Determine if circuit should be opened based on adaptive criteria."""
        # Must have minimum volume
        if len(self.request_window) < self.config.volume_threshold:
            return False

        # Must exceed failure threshold
        if self.failure_count < self.config.failure_threshold:
            return False

        # Check error percentage in recent window
        recent_failures = sum(1 for req_type, _, _ in self.request_window if req_type == 'failure')
        error_percentage = (recent_failures / len(self.request_window)) * 100

        if error_percentage < self.config.error_percentage_threshold:
            return False

        # Adaptive checks - consider response time degradation
        if len(self.response_times) >= 10:
            avg_response_time = statistics.mean(self.response_times)
            if avg_response_time > (self.config.timeout_ms / 1000) * 0.8:  # 80% of timeout
                logger.info(f"Circuit breaker {self.breaker_id} opening due to response time degradation")
                return True

        return True

    async def _should_attempt_reset(self) -> bool:
        """Check if we should attempt to reset from OPEN to HALF_OPEN."""
        if not self.last_failure_time:
            return True

        time_since_failure = datetime.now(UTC) - self.last_failure_time
        return time_since_failure.total_seconds() >= self.config.recovery_timeout

    async def _transition_to_open(self) -> None:
        """Transition circuit breaker to OPEN state."""
        if self.state != CircuitBreakerState.OPEN:
            self.state = CircuitBreakerState.OPEN
            self.state_changed_at = datetime.now(UTC)
            await self._persist_state()

            # Trigger state change callbacks
            for callback in self.state_change_callbacks:
                try:
                    await callback(self.breaker_id, CircuitBreakerState.OPEN)
                except Exception as e:
                    logger.error(f"State change callback error: {e}")

            logger.warning(f"Circuit breaker {self.breaker_id} transitioned to OPEN")

    async def _transition_to_half_open(self) -> None:
        """Transition circuit breaker to HALF_OPEN state."""
        self.state = CircuitBreakerState.HALF_OPEN
        self.success_count = 0  # Reset success count for half-open evaluation
        self.state_changed_at = datetime.now(UTC)
        await self._persist_state()

        # Trigger state change callbacks
        for callback in self.state_change_callbacks:
            try:
                await callback(self.breaker_id, CircuitBreakerState.HALF_OPEN)
            except Exception as e:
                logger.error(f"State change callback error: {e}")

        logger.info(f"Circuit breaker {self.breaker_id} transitioned to HALF_OPEN")

    async def _transition_to_closed(self) -> None:
        """Transition circuit breaker to CLOSED state."""
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0  # Reset failure count
        self.state_changed_at = datetime.now(UTC)
        await self._persist_state()

        # Trigger state change callbacks
        for callback in self.state_change_callbacks:
            try:
                await callback(self.breaker_id, CircuitBreakerState.CLOSED)
            except Exception as e:
                logger.error(f"State change callback error: {e}")

        logger.info(f"Circuit breaker {self.breaker_id} transitioned to CLOSED")

    async def _update_statistics(self, success: bool, response_time: Optional[float]) -> None:
        """Update circuit breaker statistics in database."""
        with self.session_manager.get_session() as session:
            breaker = session.query(CircuitBreakerModel).filter(
                CircuitBreakerModel.breaker_id == self.breaker_id
            ).first()

            if breaker:
                breaker.total_calls += 1
                if success:
                    breaker.successful_calls += 1
                else:
                    breaker.failed_calls += 1

                # Update average response time
                if response_time is not None and success:
                    total_response_time = breaker.average_response_time * (breaker.successful_calls - 1)
                    breaker.average_response_time = (total_response_time + response_time) / breaker.successful_calls

                breaker.updated_at = datetime.now(UTC)
                session.commit()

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

    def register_state_change_callback(self, callback: Callable) -> None:
        """Register a callback for state changes."""
        self.state_change_callbacks.append(callback)

    def register_failure_callback(self, callback: Callable) -> None:
        """Register a callback for failures."""
        self.failure_callbacks.append(callback)

    async def get_metrics(self) -> CircuitBreakerMetrics:
        """Get current circuit breaker metrics."""
        with self.session_manager.get_session() as session:
            breaker = session.query(CircuitBreakerModel).filter(
                CircuitBreakerModel.breaker_id == self.breaker_id
            ).first()

            if not breaker:
                return CircuitBreakerMetrics(
                    breaker_id=self.breaker_id,
                    service_name=self.service_name,
                    operation_name=self.operation_name,
                    state=self.state,
                    failure_count=self.failure_count,
                    success_count=self.success_count,
                    total_calls=0,
                    success_rate=0.0,
                    failure_rate=0.0,
                    average_response_time=0.0,
                    last_failure_time=self.last_failure_time,
                    state_duration=datetime.now(UTC) - self.state_changed_at,
                    uptime_percentage=100.0
                )

            success_rate = (breaker.successful_calls / breaker.total_calls * 100) if breaker.total_calls > 0 else 0
            failure_rate = (breaker.failed_calls / breaker.total_calls * 100) if breaker.total_calls > 0 else 0

            # Calculate uptime percentage (time in CLOSED state)
            total_time = datetime.now(UTC) - breaker.created_at
            uptime_percentage = 100.0  # Simplified calculation

            return CircuitBreakerMetrics(
                breaker_id=self.breaker_id,
                service_name=self.service_name,
                operation_name=self.operation_name,
                state=self.state,
                failure_count=self.failure_count,
                success_count=self.success_count,
                total_calls=breaker.total_calls,
                success_rate=success_rate,
                failure_rate=failure_rate,
                average_response_time=breaker.average_response_time,
                last_failure_time=self.last_failure_time,
                state_duration=datetime.now(UTC) - self.state_changed_at,
                uptime_percentage=uptime_percentage
            )

    async def reset(self) -> None:
        """Reset circuit breaker to initial state."""
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
        self.state_changed_at = datetime.now(UTC)
        self.request_window.clear()
        self.response_times.clear()

        await self._persist_state()
        logger.info(f"Circuit breaker {self.breaker_id} reset")


class CircuitBreakerService:
    """Service for managing multiple circuit breakers."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.circuit_breakers: Dict[str, AdaptiveCircuitBreaker] = {}
        self.default_config = CircuitBreakerConfig()

    async def get_or_create_circuit_breaker(
        self,
        service_name: str,
        operation_name: str,
        config: Optional[CircuitBreakerConfig] = None
    ) -> AdaptiveCircuitBreaker:
        """Get or create a circuit breaker for a service operation."""
        breaker_id = f"{service_name}:{operation_name}"

        if breaker_id not in self.circuit_breakers:
            if config is None:
                config = self.default_config

            self.circuit_breakers[breaker_id] = AdaptiveCircuitBreaker(
                breaker_id=breaker_id,
                service_name=service_name,
                operation_name=operation_name,
                config=config,
                session_manager=self.session_manager
            )

        return self.circuit_breakers[breaker_id]

    async def execute_with_circuit_breaker(
        self,
        service_name: str,
        operation_name: str,
        func: Callable,
        *args,
        config: Optional[CircuitBreakerConfig] = None,
        **kwargs
    ) -> Any:
        """Execute a function with circuit breaker protection."""
        circuit_breaker = await self.get_or_create_circuit_breaker(
            service_name, operation_name, config
        )
        return await circuit_breaker.call(func, *args, **kwargs)

    async def get_all_metrics(self) -> List[CircuitBreakerMetrics]:
        """Get metrics for all circuit breakers."""
        metrics = []
        for circuit_breaker in self.circuit_breakers.values():
            metric = await circuit_breaker.get_metrics()
            metrics.append(metric)
        return metrics

    async def get_service_metrics(self, service_name: str) -> List[CircuitBreakerMetrics]:
        """Get metrics for all circuit breakers of a specific service."""
        metrics = []
        for circuit_breaker in self.circuit_breakers.values():
            if circuit_breaker.service_name == service_name:
                metric = await circuit_breaker.get_metrics()
                metrics.append(metric)
        return metrics

    async def reset_circuit_breaker(self, service_name: str, operation_name: str) -> bool:
        """Reset a specific circuit breaker."""
        breaker_id = f"{service_name}:{operation_name}"
        if breaker_id in self.circuit_breakers:
            await self.circuit_breakers[breaker_id].reset()
            return True
        return False

    async def reset_all_circuit_breakers(self) -> int:
        """Reset all circuit breakers."""
        count = 0
        for circuit_breaker in self.circuit_breakers.values():
            await circuit_breaker.reset()
            count += 1
        return count

    async def calculate_service_reliability_score(self, service_name: str) -> ReliabilityScore:
        """Calculate overall reliability score for a service."""
        service_metrics = await self.get_service_metrics(service_name)

        if not service_metrics:
            return ReliabilityScore(
                service_name=service_name,
                overall_score=100.0,
                uptime_score=100.0,
                performance_score=100.0,
                error_rate_score=100.0,
                recovery_score=100.0,
                factors={},
                recommendations=[],
                calculated_at=datetime.now(UTC)
            )

        # Calculate component scores
        uptime_scores = [metric.uptime_percentage for metric in service_metrics]
        uptime_score = statistics.mean(uptime_scores)

        success_rates = [metric.success_rate for metric in service_metrics]
        error_rate_score = statistics.mean(success_rates)

        # Performance score based on response times
        response_times = [metric.average_response_time for metric in service_metrics if metric.average_response_time > 0]
        if response_times:
            avg_response_time = statistics.mean(response_times)
            # Score decreases as response time increases (assuming 5s is poor)
            performance_score = max(0, 100 - (avg_response_time / 5.0) * 100)
        else:
            performance_score = 100.0

        # Recovery score based on circuit breaker states
        open_breakers = sum(1 for metric in service_metrics if metric.state == CircuitBreakerState.OPEN)
        recovery_score = max(0, 100 - (open_breakers / len(service_metrics)) * 100)

        # Overall score (weighted average)
        weights = {
            'uptime': 0.3,
            'error_rate': 0.3,
            'performance': 0.2,
            'recovery': 0.2
        }

        overall_score = (
            uptime_score * weights['uptime'] +
            error_rate_score * weights['error_rate'] +
            performance_score * weights['performance'] +
            recovery_score * weights['recovery']
        )

        # Generate recommendations
        recommendations = []
        if uptime_score < 95:
            recommendations.append("Improve service uptime - consider redundancy and failover mechanisms")
        if error_rate_score < 90:
            recommendations.append("Reduce error rate - investigate and fix common failure causes")
        if performance_score < 80:
            recommendations.append("Optimize performance - response times are above acceptable thresholds")
        if recovery_score < 90:
            recommendations.append("Improve recovery mechanisms - some circuit breakers are frequently open")

        return ReliabilityScore(
            service_name=service_name,
            overall_score=round(overall_score, 1),
            uptime_score=round(uptime_score, 1),
            performance_score=round(performance_score, 1),
            error_rate_score=round(error_rate_score, 1),
            recovery_score=round(recovery_score, 1),
            factors={
                'circuit_breakers': len(service_metrics),
                'open_breakers': open_breakers,
                'average_response_time': statistics.mean(response_times) if response_times else 0,
                'total_calls': sum(metric.total_calls for metric in service_metrics)
            },
            recommendations=recommendations,
            calculated_at=datetime.now(UTC)
        )