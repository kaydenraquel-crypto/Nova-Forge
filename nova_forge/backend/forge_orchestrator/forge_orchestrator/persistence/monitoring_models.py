"""Database models for monitoring system."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Dict, List, Optional
from enum import Enum

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


class MonitoringStatus(str, Enum):
    """Status levels for monitoring metrics."""
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class MonitoringType(str, Enum):
    """Types of monitoring."""
    COMPLIANCE = "compliance"
    PROGRESS = "progress"
    QUALITY = "quality"
    INTEGRATION = "integration"


class MonitoringMetricModel(SQLModel, table=True):
    """Stores monitoring metrics and health checks."""

    __tablename__ = "monitoring_metrics"

    id: Optional[int] = Field(default=None, primary_key=True)
    metric_name: str = Field(index=True)
    metric_type: MonitoringType = Field(index=True)
    value: float
    threshold: Optional[float] = Field(default=None)
    status: MonitoringStatus = Field(index=True)
    metric_data_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    measured_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class AlertModel(SQLModel, table=True):
    """Stores monitoring alerts."""

    __tablename__ = "monitoring_alerts"

    id: Optional[int] = Field(default=None, primary_key=True)
    alert_type: MonitoringType = Field(index=True)
    severity: AlertSeverity = Field(index=True)
    title: str
    description: str
    recommendation: str
    assigned_to: Optional[str] = Field(default=None)
    is_resolved: bool = Field(default=False, index=True)
    resolved_at: Optional[datetime] = Field(default=None)
    metric_data_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class ComplianceCheckModel(SQLModel, table=True):
    """Stores compliance monitoring results."""

    __tablename__ = "compliance_checks"

    id: Optional[int] = Field(default=None, primary_key=True)
    file_path: str = Field(index=True)
    check_type: str = Field(index=True)  # api_endpoint, auth_middleware, db_model, etc.
    is_compliant: bool = Field(index=True)
    violations: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    score: float = Field(default=0.0)
    metric_data_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class ProgressTrackingModel(SQLModel, table=True):
    """Stores progress tracking metrics."""

    __tablename__ = "progress_tracking"

    id: Optional[int] = Field(default=None, primary_key=True)
    date: datetime = Field(index=True)
    tasks_started: int = Field(default=0)
    tasks_completed: int = Field(default=0)
    tasks_blocked: int = Field(default=0)
    velocity: float = Field(default=0.0)  # tasks per day
    agent_utilization: float = Field(default=0.0)  # percentage
    bottlenecks: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metric_data_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))


class QualityMetricModel(SQLModel, table=True):
    """Stores quality metrics."""

    __tablename__ = "quality_metrics"

    id: Optional[int] = Field(default=None, primary_key=True)
    metric_name: str = Field(index=True)  # test_coverage, security_score, etc.
    value: float
    threshold: float
    is_passing: bool = Field(index=True)
    file_path: Optional[str] = Field(default=None)
    details: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    measured_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class IntegrationHealthModel(SQLModel, table=True):
    """Stores integration health checks."""

    __tablename__ = "integration_health"

    id: Optional[int] = Field(default=None, primary_key=True)
    integration_point: str = Field(index=True)  # claude_codex, api_contract, etc.
    is_healthy: bool = Field(index=True)
    response_time: Optional[float] = Field(default=None)
    error_rate: float = Field(default=0.0)
    last_error: Optional[str] = Field(default=None)
    dependencies: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metric_data_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class DailyReportModel(SQLModel, table=True):
    """Stores daily monitoring reports."""

    __tablename__ = "daily_reports"

    id: Optional[int] = Field(default=None, primary_key=True)
    report_date: datetime = Field(index=True)
    overall_status: MonitoringStatus = Field(index=True)
    compliance_score: float = Field(default=0.0)
    progress_score: float = Field(default=0.0)
    quality_score: float = Field(default=0.0)
    integration_score: float = Field(default=0.0)
    active_alerts: int = Field(default=0)
    critical_issues: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    recommendations: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metric_data_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))