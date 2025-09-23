"""Circuit breaker and reliability models."""

from __future__ import annotations

from datetime import datetime, UTC, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Union, Callable
from dataclasses import dataclass, field
from uuid import uuid4

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON, Index
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class CircuitBreakerState(str, Enum):
    """Circuit breaker states."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class RetryStrategy(str, Enum):
    """Retry strategy types."""
    FIXED_DELAY = "fixed_delay"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIBONACCI_BACKOFF = "fibonacci_backoff"
    CUSTOM = "custom"


class DegradationLevel(str, Enum):
    """Service degradation levels."""
    NONE = "none"
    MINIMAL = "minimal"
    MODERATE = "moderate"
    SEVERE = "severe"
    EMERGENCY = "emergency"


class FailureType(str, Enum):
    """Types of failures that can be detected."""
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    HTTP_ERROR = "http_error"
    AUTHENTICATION_ERROR = "authentication_error"
    RATE_LIMIT_ERROR = "rate_limit_error"
    VALIDATION_ERROR = "validation_error"
    INTERNAL_ERROR = "internal_error"
    DEPENDENCY_ERROR = "dependency_error"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    UNKNOWN = "unknown"


@dataclass
class FailureContext:
    """Context information about a failure."""
    failure_type: FailureType
    error_message: str
    timestamp: datetime
    duration_ms: Optional[float] = None
    http_status_code: Optional[int] = None
    retry_count: int = 0
    correlation_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration."""
    failure_threshold: int = 5  # Number of failures to open circuit
    recovery_timeout: int = 60  # Seconds to wait before half-open
    success_threshold: int = 3  # Successful calls to close circuit
    timeout_ms: int = 5000  # Call timeout in milliseconds
    monitored_errors: List[FailureType] = field(default_factory=lambda: [
        FailureType.TIMEOUT,
        FailureType.CONNECTION_ERROR,
        FailureType.HTTP_ERROR,
        FailureType.INTERNAL_ERROR
    ])
    volume_threshold: int = 10  # Minimum requests to consider opening
    error_percentage_threshold: float = 50.0  # Error percentage to open


@dataclass
class RetryConfig:
    """Retry configuration."""
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    max_attempts: int = 3
    base_delay_ms: int = 1000
    max_delay_ms: int = 30000
    backoff_multiplier: float = 2.0
    jitter: bool = True
    retryable_errors: List[FailureType] = field(default_factory=lambda: [
        FailureType.TIMEOUT,
        FailureType.CONNECTION_ERROR,
        FailureType.RATE_LIMIT_ERROR,
        FailureType.INTERNAL_ERROR
    ])


@dataclass
class DegradationConfig:
    """Service degradation configuration."""
    enabled: bool = True
    levels: Dict[DegradationLevel, Dict[str, Any]] = field(default_factory=lambda: {
        DegradationLevel.MINIMAL: {
            "disable_features": ["analytics", "recommendations"],
            "reduce_quality": False,
            "cache_extend": True
        },
        DegradationLevel.MODERATE: {
            "disable_features": ["analytics", "recommendations", "real_time_updates"],
            "reduce_quality": True,
            "cache_extend": True,
            "read_only": False
        },
        DegradationLevel.SEVERE: {
            "disable_features": ["analytics", "recommendations", "real_time_updates", "background_jobs"],
            "reduce_quality": True,
            "cache_extend": True,
            "read_only": True
        },
        DegradationLevel.EMERGENCY: {
            "disable_features": ["*"],
            "reduce_quality": True,
            "cache_extend": True,
            "read_only": True,
            "serve_static_only": True
        }
    })
    trigger_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "error_rate": 0.1,  # 10% error rate
        "response_time_p95": 5000,  # 5 seconds
        "cpu_utilization": 0.8,  # 80% CPU
        "memory_utilization": 0.9,  # 90% memory
        "dependency_failures": 0.3  # 30% dependency failures
    })


class CircuitBreakerModel(Base):
    """Circuit breaker state persistence model."""
    __tablename__ = "circuit_breakers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    breaker_id = Column(String(255), unique=True, nullable=False, index=True)
    service_name = Column(String(255), nullable=False, index=True)
    operation_name = Column(String(255), nullable=False, index=True)

    # Current state
    state = Column(String(50), nullable=False, default=CircuitBreakerState.CLOSED.value)
    failure_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    last_failure_time = Column(DateTime(timezone=True))
    state_changed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    # Configuration
    config = Column(JSON, nullable=False)

    # Statistics
    total_calls = Column(Integer, default=0)
    successful_calls = Column(Integer, default=0)
    failed_calls = Column(Integer, default=0)
    average_response_time = Column(Float, default=0.0)

    # Metadata
    metadata = Column(JSON, default=dict)
    tags = Column(JSON, default=list)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # Indexes
    __table_args__ = (
        Index('idx_circuit_breaker_service_op', 'service_name', 'operation_name'),
        Index('idx_circuit_breaker_state', 'state', 'state_changed_at'),
    )


class RetryExecutionModel(Base):
    """Retry execution tracking model."""
    __tablename__ = "retry_executions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    execution_id = Column(String(255), unique=True, nullable=False, index=True)
    correlation_id = Column(String(255), index=True)

    # Target information
    service_name = Column(String(255), nullable=False, index=True)
    operation_name = Column(String(255), nullable=False)
    target_endpoint = Column(String(500))

    # Retry configuration used
    retry_config = Column(JSON, nullable=False)

    # Execution details
    max_attempts = Column(Integer, nullable=False)
    current_attempt = Column(Integer, default=1)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    completed_at = Column(DateTime(timezone=True))

    # Results
    success = Column(Boolean)
    final_error = Column(String(2000))
    total_duration_ms = Column(Float)

    # Attempt history (JSON array of attempt details)
    attempts = Column(JSON, default=list)

    # Metadata
    metadata = Column(JSON, default=dict)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # Indexes
    __table_args__ = (
        Index('idx_retry_service_op', 'service_name', 'operation_name'),
        Index('idx_retry_correlation', 'correlation_id'),
        Index('idx_retry_completion', 'completed_at', 'success'),
    )


class DegradationEventModel(Base):
    """Service degradation event tracking model."""
    __tablename__ = "degradation_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(255), unique=True, nullable=False, index=True)

    # Service information
    service_name = Column(String(255), nullable=False, index=True)
    degradation_level = Column(String(50), nullable=False, index=True)

    # Trigger information
    trigger_reason = Column(String(500), nullable=False)
    trigger_metrics = Column(JSON, default=dict)
    trigger_thresholds = Column(JSON, default=dict)

    # Degradation details
    features_disabled = Column(JSON, default=list)
    configuration_changes = Column(JSON, default=dict)

    # Timeline
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    ended_at = Column(DateTime(timezone=True))
    duration_seconds = Column(Float)

    # Recovery information
    recovered_automatically = Column(Boolean)
    recovery_trigger = Column(String(500))

    # Impact metrics
    requests_affected = Column(Integer, default=0)
    performance_impact = Column(JSON, default=dict)

    # Metadata
    metadata = Column(JSON, default=dict)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # Indexes
    __table_args__ = (
        Index('idx_degradation_service_level', 'service_name', 'degradation_level'),
        Index('idx_degradation_timeline', 'started_at', 'ended_at'),
        Index('idx_degradation_recovery', 'recovered_automatically'),
    )


@dataclass
class CircuitBreakerMetrics:
    """Circuit breaker metrics."""
    breaker_id: str
    service_name: str
    operation_name: str
    state: CircuitBreakerState
    failure_count: int
    success_count: int
    total_calls: int
    success_rate: float
    failure_rate: float
    average_response_time: float
    last_failure_time: Optional[datetime]
    state_duration: timedelta
    uptime_percentage: float


@dataclass
class RetryMetrics:
    """Retry execution metrics."""
    service_name: str
    operation_name: str
    total_executions: int
    successful_executions: int
    failed_executions: int
    success_rate: float
    average_attempts: float
    average_duration_ms: float
    common_failure_types: List[Tuple[FailureType, int]]


@dataclass
class DegradationMetrics:
    """Degradation metrics."""
    service_name: str
    current_level: DegradationLevel
    total_events: int
    total_duration_hours: float
    average_event_duration: float
    recovery_rate: float
    impact_summary: Dict[str, Any]


@dataclass
class ReliabilityScore:
    """Overall reliability score for a service."""
    service_name: str
    overall_score: float  # 0-100
    uptime_score: float
    performance_score: float
    error_rate_score: float
    recovery_score: float
    factors: Dict[str, float]
    recommendations: List[str]
    calculated_at: datetime