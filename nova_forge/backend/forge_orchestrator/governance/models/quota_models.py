"""Resource quota and governance data models."""

from __future__ import annotations

from datetime import datetime, UTC
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class ResourceType(str, Enum):
    """Types of resources that can be tracked and managed."""
    CPU_CORE = "cpu_core"
    MEMORY_GB = "memory_gb"
    STORAGE_GB = "storage_gb"
    NETWORK_BANDWIDTH = "network_bandwidth"
    GPU_UNIT = "gpu_unit"
    DATABASE_CONNECTION = "database_connection"
    API_REQUEST = "api_request"
    EXECUTION_MINUTE = "execution_minute"
    WORKFLOW_EXECUTION = "workflow_execution"
    AGENT_SLOT = "agent_slot"
    CUSTOM = "custom"


class QuotaScope(str, Enum):
    """Scope levels for quota application."""
    GLOBAL = "global"
    ORGANIZATION = "organization"
    PROJECT = "project"
    USER = "user"
    TEAM = "team"
    ENVIRONMENT = "environment"


class QuotaStatus(str, Enum):
    """Quota status indicators."""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    EXCEEDED = "exceeded"
    WARNING = "warning"
    EXPIRED = "expired"


class CostCategory(str, Enum):
    """Cost categorization for tracking."""
    COMPUTE = "compute"
    STORAGE = "storage"
    NETWORK = "network"
    SOFTWARE_LICENSE = "software_license"
    INFRASTRUCTURE = "infrastructure"
    OPERATIONAL = "operational"
    DEVELOPMENT = "development"
    TESTING = "testing"


@dataclass
class QuotaDimension:
    """Individual dimension of a multi-dimensional quota."""
    resource_type: ResourceType
    limit: float
    unit: str
    current_usage: float = 0.0
    reserved: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def available(self) -> float:
        """Get available quota (limit - current_usage - reserved)."""
        return max(0, self.limit - self.current_usage - self.reserved)

    @property
    def utilization_percentage(self) -> float:
        """Get utilization as percentage."""
        if self.limit == 0:
            return 0.0
        return (self.current_usage / self.limit) * 100

    @property
    def is_exceeded(self) -> bool:
        """Check if quota is exceeded."""
        return self.current_usage > self.limit


class ResourceQuotaModel(Base):
    """Multi-dimensional resource quota model."""
    __tablename__ = "resource_quotas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    quota_id = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(String(1000))
    scope = Column(String(50), nullable=False, index=True)  # QuotaScope
    scope_id = Column(String(255), nullable=False, index=True)  # ID of the scoped entity
    status = Column(String(50), nullable=False, default=QuotaStatus.ACTIVE.value)

    # Multi-dimensional quota stored as JSON
    dimensions = Column(JSON, nullable=False, default=list)

    # Enforcement settings
    enforcement_enabled = Column(Boolean, default=True)
    soft_limit_percentage = Column(Float, default=80.0)  # Warn at 80%
    hard_limit_percentage = Column(Float, default=100.0)  # Block at 100%

    # Temporal settings
    reset_period = Column(String(50))  # daily, weekly, monthly, yearly, never
    last_reset = Column(DateTime(timezone=True))
    next_reset = Column(DateTime(timezone=True))

    # Metadata and tracking
    tags = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))
    expires_at = Column(DateTime(timezone=True))

    # Relationships
    usage_records = relationship("ResourceUsageModel", back_populates="quota", cascade="all, delete-orphan")
    cost_allocations = relationship("CostAllocationModel", back_populates="quota", cascade="all, delete-orphan")

    # Indexes for efficient querying
    __table_args__ = (
        Index('idx_quota_scope_status', 'scope', 'scope_id', 'status'),
        Index('idx_quota_enforcement', 'enforcement_enabled', 'status'),
    )


class ResourceUsageModel(Base):
    """Resource usage tracking model."""
    __tablename__ = "resource_usage"

    id = Column(Integer, primary_key=True, autoincrement=True)
    usage_id = Column(String(255), unique=True, nullable=False, index=True)
    quota_id = Column(String(255), ForeignKey('resource_quotas.quota_id'), nullable=False, index=True)

    # Resource details
    resource_type = Column(String(50), nullable=False, index=True)
    resource_id = Column(String(255), index=True)  # ID of specific resource instance

    # Usage metrics
    amount_used = Column(Float, nullable=False)
    unit = Column(String(50), nullable=False)
    duration_seconds = Column(Integer)  # For time-based resources

    # Context
    operation = Column(String(255))  # What operation caused this usage
    source = Column(String(255))  # What system/service recorded this
    correlation_id = Column(String(255), index=True)  # For correlating related usage

    # Cost information
    unit_cost = Column(Float)
    total_cost = Column(Float)
    cost_category = Column(String(50))  # CostCategory
    billing_period = Column(String(50))

    # Metadata
    metadata = Column(JSON, default=dict)

    # Timestamps
    started_at = Column(DateTime(timezone=True), nullable=False)
    ended_at = Column(DateTime(timezone=True))
    recorded_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    # Relationships
    quota = relationship("ResourceQuotaModel", back_populates="usage_records")

    # Indexes for efficient querying
    __table_args__ = (
        Index('idx_usage_quota_time', 'quota_id', 'started_at', 'ended_at'),
        Index('idx_usage_resource_time', 'resource_type', 'started_at'),
        Index('idx_usage_correlation', 'correlation_id'),
    )


class CostAllocationModel(Base):
    """Cost allocation and tracking model."""
    __tablename__ = "cost_allocations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    allocation_id = Column(String(255), unique=True, nullable=False, index=True)
    quota_id = Column(String(255), ForeignKey('resource_quotas.quota_id'), nullable=False, index=True)

    # Cost details
    cost_category = Column(String(50), nullable=False, index=True)  # CostCategory
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="USD")

    # Allocation details
    allocation_method = Column(String(50))  # fixed, proportional, usage_based
    allocation_basis = Column(String(255))  # What the allocation is based on

    # Time period
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)
    billing_month = Column(String(20), index=True)  # YYYY-MM format

    # Source tracking
    source_system = Column(String(255))
    source_reference = Column(String(255))

    # Approval and processing
    approved = Column(Boolean, default=False)
    approved_by = Column(String(255))
    approved_at = Column(DateTime(timezone=True))
    processed = Column(Boolean, default=False)
    processed_at = Column(DateTime(timezone=True))

    # Metadata
    description = Column(String(1000))
    metadata = Column(JSON, default=dict)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # Relationships
    quota = relationship("ResourceQuotaModel", back_populates="cost_allocations")

    # Indexes for efficient querying
    __table_args__ = (
        Index('idx_cost_quota_period', 'quota_id', 'period_start', 'period_end'),
        Index('idx_cost_category_month', 'cost_category', 'billing_month'),
        Index('idx_cost_approval', 'approved', 'processed'),
    )


class BudgetModel(Base):
    """Budget management model."""
    __tablename__ = "budgets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    budget_id = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(String(1000))

    # Budget scope
    scope = Column(String(50), nullable=False, index=True)
    scope_id = Column(String(255), nullable=False, index=True)

    # Budget amounts
    total_amount = Column(Float, nullable=False)
    currency = Column(String(10), default="USD")

    # Period
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)
    period_type = Column(String(50))  # monthly, quarterly, yearly, custom

    # Allocation by category
    category_allocations = Column(JSON, default=dict)  # category -> amount

    # Thresholds and alerts
    warning_threshold = Column(Float, default=80.0)  # Percentage
    critical_threshold = Column(Float, default=95.0)  # Percentage
    alert_enabled = Column(Boolean, default=True)

    # Status
    status = Column(String(50), default="active")
    frozen = Column(Boolean, default=False)

    # Metadata
    tags = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # Indexes
    __table_args__ = (
        Index('idx_budget_scope_period', 'scope', 'scope_id', 'period_start', 'period_end'),
        Index('idx_budget_status', 'status', 'frozen'),
    )


@dataclass
class QuotaViolation:
    """Quota violation information."""
    quota_id: str
    resource_type: ResourceType
    current_usage: float
    limit: float
    excess_amount: float
    timestamp: datetime
    severity: str  # warning, critical
    message: str
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UsagePattern:
    """Usage pattern analysis result."""
    resource_type: ResourceType
    pattern_type: str  # spike, steady, cyclical, irregular
    confidence: float
    peak_usage: float
    average_usage: float
    peak_times: List[str]  # Time periods when peaks occur
    recommendations: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CostForecast:
    """Cost forecasting result."""
    period: str
    total_forecast: float
    category_forecasts: Dict[str, float]
    confidence_interval: Tuple[float, float]
    assumptions: List[str]
    risk_factors: List[str]
    methodology: str
    generated_at: datetime