"""
Circuit Breaker Implementation for Nova Forge

Provides robust circuit breaker patterns for fault tolerance, preventing
cascading failures and enabling automatic recovery mechanisms.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Union
import threading
from collections import deque
import json

logger = logging.getLogger(__name__)


class CircuitBreakerState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Blocking requests
    HALF_OPEN = "half_open"  # Testing recovery


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker behavior."""
    failure_threshold: int = 5  # Number of failures to open circuit
    recovery_timeout: float = 60.0  # Seconds before attempting recovery
    success_threshold: int = 3  # Successful calls to close circuit in half-open state
    timeout: float = 30.0  # Request timeout in seconds

    # Advanced settings
    failure_rate_threshold: float = 0.5  # Failure rate threshold (0-1)
    minimum_requests: int = 10  # Minimum requests before considering failure rate
    sliding_window_size: int = 100  # Size of sliding window for failure tracking
    half_open_max_calls: int = 5  # Maximum calls in half-open state

    # Monitoring settings
    monitor_interval: float = 10.0  # Health monitoring interval in seconds
    metrics_retention: int = 1000  # Number of metrics entries to retain


@dataclass
class CircuitBreakerMetrics:
    """Metrics for circuit breaker monitoring."""
    name: str
    state: CircuitBreakerState
    failure_count: int = 0
    success_count: int = 0
    total_calls: int = 0
    failure_rate: float = 0.0
    last_failure_time: Optional[datetime] = None
    state_changed_time: Optional[datetime] = None
    total_open_time: timedelta = field(default_factory=lambda: timedelta())
    half_open_attempts: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "total_calls": self.total_calls,
            "failure_rate": self.failure_rate,
            "last_failure_time": self.last_failure_time.isoformat() if self.last_failure_time else None,
            "state_changed_time": self.state_changed_time.isoformat() if self.state_changed_time else None,
            "total_open_time": self.total_open_time.total_seconds(),
            "half_open_attempts": self.half_open_attempts
        }


class CircuitBreakerError(Exception):
    """Base exception for circuit breaker errors."""
    pass


class CircuitOpenError(CircuitBreakerError):
    """Raised when circuit breaker is open."""
    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after


class CircuitBreaker:
    """
    Circuit breaker implementation with advanced failure detection and recovery.

    Features:
    - Multiple failure detection strategies
    - Sliding window failure tracking
    - Configurable recovery behavior
    - Comprehensive metrics collection
    - Thread-safe operation
    """

    def __init__(self, name: str, config: Optional[CircuitBreakerConfig] = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()

        # State management
        self._state = CircuitBreakerState.CLOSED
        self._state_changed_time = datetime.now()
        self._lock = threading.RLock()

        # Failure tracking
        self._failure_count = 0
        self._success_count = 0
        self._total_calls = 0
        self._last_failure_time: Optional[datetime] = None
        self._half_open_attempts = 0

        # Sliding window for failure rate calculation
        self._call_history: deque = deque(maxlen=self.config.sliding_window_size)

        # Metrics and monitoring
        self._metrics_history: deque = deque(maxlen=self.config.metrics_retention)
        self._total_open_time = timedelta()
        self._last_open_time: Optional[datetime] = None

        # Event handlers
        self._state_change_handlers: List[Callable] = []

        logger.info(f"Circuit breaker '{name}' initialized")

    @property
    def state(self) -> CircuitBreakerState:
        """Get current circuit breaker state."""
        with self._lock:
            return self._state

    @property
    def is_closed(self) -> bool:
        """Check if circuit breaker is closed (normal operation)."""
        return self.state == CircuitBreakerState.CLOSED

    @property
    def is_open(self) -> bool:
        """Check if circuit breaker is open (blocking requests)."""
        return self.state == CircuitBreakerState.OPEN

    @property
    def is_half_open(self) -> bool:
        """Check if circuit breaker is half-open (testing recovery)."""
        return self.state == CircuitBreakerState.HALF_OPEN

    def add_state_change_handler(self, handler: Callable[[CircuitBreakerState, CircuitBreakerState], None]) -> None:
        """Add a state change event handler."""
        self._state_change_handlers.append(handler)

    def record_success(self) -> None:
        """Record a successful operation."""
        with self._lock:
            self._success_count += 1
            self._total_calls += 1
            self._call_history.append((datetime.now(), True))

            # Handle state transitions based on success
            if self._state == CircuitBreakerState.HALF_OPEN:
                self._half_open_attempts += 1
                if self._half_open_attempts >= self.config.success_threshold:
                    self._transition_to_closed()

            self._update_metrics()

    def record_failure(self, exception: Optional[Exception] = None) -> None:
        """Record a failed operation."""
        with self._lock:
            self._failure_count += 1
            self._total_calls += 1
            self._last_failure_time = datetime.now()
            self._call_history.append((self._last_failure_time, False))

            # Check if we should open the circuit
            if self._state == CircuitBreakerState.CLOSED:
                if self._should_open_circuit():
                    self._transition_to_open()
            elif self._state == CircuitBreakerState.HALF_OPEN:
                # Any failure in half-open state transitions back to open
                self._transition_to_open()

            self._update_metrics()

            if exception:
                logger.warning(f"Circuit breaker '{self.name}' recorded failure: {exception}")

    def _should_open_circuit(self) -> bool:
        """Determine if circuit should be opened based on failure criteria."""
        # Check simple failure count threshold
        if self._failure_count >= self.config.failure_threshold:
            return True

        # Check failure rate threshold (if we have minimum requests)
        if self._total_calls >= self.config.minimum_requests:
            failure_rate = self._calculate_failure_rate()
            if failure_rate >= self.config.failure_rate_threshold:
                return True

        return False

    def _calculate_failure_rate(self) -> float:
        """Calculate current failure rate from sliding window."""
        if not self._call_history:
            return 0.0

        # Calculate failure rate from recent calls
        now = datetime.now()
        window_duration = timedelta(minutes=5)  # 5-minute sliding window

        recent_calls = [
            (timestamp, success) for timestamp, success in self._call_history
            if now - timestamp <= window_duration
        ]

        if not recent_calls:
            return 0.0

        failures = sum(1 for _, success in recent_calls if not success)
        return failures / len(recent_calls)

    def _transition_to_open(self) -> None:
        """Transition circuit breaker to open state."""
        old_state = self._state
        self._state = CircuitBreakerState.OPEN
        self._state_changed_time = datetime.now()
        self._last_open_time = self._state_changed_time
        self._half_open_attempts = 0

        logger.warning(f"Circuit breaker '{self.name}' opened due to failures")
        self._notify_state_change(old_state, self._state)

    def _transition_to_half_open(self) -> None:
        """Transition circuit breaker to half-open state."""
        old_state = self._state
        self._state = CircuitBreakerState.HALF_OPEN
        self._state_changed_time = datetime.now()

        # Update total open time
        if self._last_open_time:
            self._total_open_time += self._state_changed_time - self._last_open_time

        logger.info(f"Circuit breaker '{self.name}' transitioned to half-open for testing")
        self._notify_state_change(old_state, self._state)

    def _transition_to_closed(self) -> None:
        """Transition circuit breaker to closed state."""
        old_state = self._state
        self._state = CircuitBreakerState.CLOSED
        self._state_changed_time = datetime.now()
        self._failure_count = 0  # Reset failure count
        self._half_open_attempts = 0

        logger.info(f"Circuit breaker '{self.name}' closed - normal operation resumed")
        self._notify_state_change(old_state, self._state)

    def _notify_state_change(self, old_state: CircuitBreakerState, new_state: CircuitBreakerState) -> None:
        """Notify registered handlers of state change."""
        for handler in self._state_change_handlers:
            try:
                handler(old_state, new_state)
            except Exception as e:
                logger.error(f"Error in circuit breaker state change handler: {e}")

    def _can_attempt_call(self) -> bool:
        """Check if a call can be attempted in current state."""
        if self._state == CircuitBreakerState.CLOSED:
            return True
        elif self._state == CircuitBreakerState.OPEN:
            # Check if recovery timeout has passed
            if self._state_changed_time:
                time_since_open = datetime.now() - self._state_changed_time
                if time_since_open.total_seconds() >= self.config.recovery_timeout:
                    self._transition_to_half_open()
                    return True
            return False
        elif self._state == CircuitBreakerState.HALF_OPEN:
            # Allow limited calls in half-open state
            return self._half_open_attempts < self.config.half_open_max_calls

        return False

    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute a function through the circuit breaker.

        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            CircuitOpenError: If circuit is open
            Exception: Any exception from the wrapped function
        """
        with self._lock:
            if not self._can_attempt_call():
                retry_after = None
                if self._state == CircuitBreakerState.OPEN and self._state_changed_time:
                    elapsed = datetime.now() - self._state_changed_time
                    retry_after = max(0, self.config.recovery_timeout - elapsed.total_seconds())

                raise CircuitOpenError(
                    f"Circuit breaker '{self.name}' is {self._state.value}",
                    retry_after=retry_after
                )

        start_time = time.time()

        try:
            # Execute function with timeout
            if asyncio.iscoroutinefunction(func):
                result = await asyncio.wait_for(
                    func(*args, **kwargs),
                    timeout=self.config.timeout
                )
            else:
                # Run sync function in thread pool with timeout
                result = await asyncio.wait_for(
                    asyncio.get_event_loop().run_in_executor(None, func, *args, **kwargs),
                    timeout=self.config.timeout
                )

            # Record success
            self.record_success()
            return result

        except asyncio.TimeoutError as e:
            # Timeout is considered a failure
            timeout_error = Exception(f"Function call timed out after {self.config.timeout}s")
            self.record_failure(timeout_error)
            raise timeout_error

        except Exception as e:
            # Record failure and re-raise
            self.record_failure(e)
            raise

    def call_sync(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute a synchronous function through the circuit breaker.

        For use in non-async contexts.
        """
        with self._lock:
            if not self._can_attempt_call():
                retry_after = None
                if self._state == CircuitBreakerState.OPEN and self._state_changed_time:
                    elapsed = datetime.now() - self._state_changed_time
                    retry_after = max(0, self.config.recovery_timeout - elapsed.total_seconds())

                raise CircuitOpenError(
                    f"Circuit breaker '{self.name}' is {self._state.value}",
                    retry_after=retry_after
                )

        try:
            result = func(*args, **kwargs)
            self.record_success()
            return result

        except Exception as e:
            self.record_failure(e)
            raise

    def reset(self) -> None:
        """Reset circuit breaker to closed state and clear metrics."""
        with self._lock:
            old_state = self._state
            self._state = CircuitBreakerState.CLOSED
            self._state_changed_time = datetime.now()
            self._failure_count = 0
            self._success_count = 0
            self._total_calls = 0
            self._last_failure_time = None
            self._half_open_attempts = 0
            self._call_history.clear()

            logger.info(f"Circuit breaker '{self.name}' manually reset")

            if old_state != self._state:
                self._notify_state_change(old_state, self._state)

    def force_open(self) -> None:
        """Force circuit breaker to open state."""
        with self._lock:
            old_state = self._state
            self._transition_to_open()
            logger.warning(f"Circuit breaker '{self.name}' manually forced open")

    def get_metrics(self) -> CircuitBreakerMetrics:
        """Get current circuit breaker metrics."""
        with self._lock:
            return CircuitBreakerMetrics(
                name=self.name,
                state=self._state,
                failure_count=self._failure_count,
                success_count=self._success_count,
                total_calls=self._total_calls,
                failure_rate=self._calculate_failure_rate(),
                last_failure_time=self._last_failure_time,
                state_changed_time=self._state_changed_time,
                total_open_time=self._total_open_time,
                half_open_attempts=self._half_open_attempts
            )

    def _update_metrics(self) -> None:
        """Update metrics history."""
        metrics = self.get_metrics()
        self._metrics_history.append({
            "timestamp": datetime.now().isoformat(),
            "metrics": metrics.to_dict()
        })

    def get_metrics_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get historical metrics."""
        with self._lock:
            history = list(self._metrics_history)
            if limit:
                history = history[-limit:]
            return history


class CircuitBreakerManager:
    """
    Manager for multiple circuit breakers with centralized configuration and monitoring.
    """

    def __init__(self, default_config: Optional[CircuitBreakerConfig] = None):
        self.default_config = default_config or CircuitBreakerConfig()
        self._breakers: Dict[str, CircuitBreaker] = {}
        self._lock = threading.RLock()

        # Global event handlers
        self._global_state_change_handlers: List[Callable] = []

        logger.info("Circuit breaker manager initialized")

    def create_breaker(
        self,
        name: str,
        config: Optional[CircuitBreakerConfig] = None
    ) -> CircuitBreaker:
        """Create a new circuit breaker."""
        with self._lock:
            if name in self._breakers:
                raise ValueError(f"Circuit breaker '{name}' already exists")

            breaker_config = config or self.default_config
            breaker = CircuitBreaker(name, breaker_config)

            # Add global state change handler
            breaker.add_state_change_handler(self._handle_state_change)

            self._breakers[name] = breaker
            logger.info(f"Created circuit breaker: {name}")

            return breaker

    def get_breaker(self, name: str) -> Optional[CircuitBreaker]:
        """Get an existing circuit breaker."""
        return self._breakers.get(name)

    def get_or_create_breaker(
        self,
        name: str,
        config: Optional[CircuitBreakerConfig] = None
    ) -> CircuitBreaker:
        """Get existing circuit breaker or create new one."""
        breaker = self.get_breaker(name)
        if breaker is None:
            breaker = self.create_breaker(name, config)
        return breaker

    def remove_breaker(self, name: str) -> bool:
        """Remove a circuit breaker."""
        with self._lock:
            if name in self._breakers:
                del self._breakers[name]
                logger.info(f"Removed circuit breaker: {name}")
                return True
            return False

    def list_breakers(self) -> List[str]:
        """List all circuit breaker names."""
        return list(self._breakers.keys())

    def get_all_metrics(self) -> Dict[str, CircuitBreakerMetrics]:
        """Get metrics for all circuit breakers."""
        with self._lock:
            return {name: breaker.get_metrics() for name, breaker in self._breakers.items()}

    def reset_all(self) -> None:
        """Reset all circuit breakers."""
        with self._lock:
            for breaker in self._breakers.values():
                breaker.reset()
            logger.info("Reset all circuit breakers")

    def add_global_state_change_handler(
        self,
        handler: Callable[[str, CircuitBreakerState, CircuitBreakerState], None]
    ) -> None:
        """Add a global state change handler for all circuit breakers."""
        self._global_state_change_handlers.append(handler)

    def _handle_state_change(
        self,
        old_state: CircuitBreakerState,
        new_state: CircuitBreakerState
    ) -> None:
        """Handle state changes from circuit breakers."""
        # Find which breaker changed state
        for name, breaker in self._breakers.items():
            if breaker.state == new_state:
                for handler in self._global_state_change_handlers:
                    try:
                        handler(name, old_state, new_state)
                    except Exception as e:
                        logger.error(f"Error in global state change handler: {e}")
                break


# Global circuit breaker manager
_circuit_breaker_manager: Optional[CircuitBreakerManager] = None


def get_circuit_breaker_manager() -> CircuitBreakerManager:
    """Get the global circuit breaker manager."""
    global _circuit_breaker_manager
    if _circuit_breaker_manager is None:
        _circuit_breaker_manager = CircuitBreakerManager()
    return _circuit_breaker_manager


def circuit_breaker(
    name: str,
    config: Optional[CircuitBreakerConfig] = None
) -> Callable:
    """
    Decorator for applying circuit breaker pattern to functions.

    Usage:
        @circuit_breaker("my_service")
        async def my_service_call():
            # Service call implementation
            pass
    """
    def decorator(func: Callable) -> Callable:
        manager = get_circuit_breaker_manager()
        breaker = manager.get_or_create_breaker(name, config)

        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                return await breaker.call(func, *args, **kwargs)
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                return breaker.call_sync(func, *args, **kwargs)
            return sync_wrapper

    return decorator