"""Schemas for monitoring system API responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from enum import Enum

from pydantic import BaseModel, Field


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


class MonitoringMetric(BaseModel):
    """Monitoring metric response."""
    id: Optional[int] = None
    metric_name: str
    metric_type: MonitoringType
    value: float
    threshold: Optional[float] = None
    status: MonitoringStatus
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)
    measured_at: datetime


class Alert(BaseModel):
    """Alert response."""
    id: Optional[int] = None
    alert_type: MonitoringType
    severity: AlertSeverity
    title: str
    description: str
    recommendation: str
    assigned_to: Optional[str] = None
    is_resolved: bool = False
    resolved_at: Optional[datetime] = None
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AlertCreate(BaseModel):
    """Create alert request."""
    alert_type: MonitoringType
    severity: AlertSeverity
    title: str
    description: str
    recommendation: str
    assigned_to: Optional[str] = None
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)


class ComplianceCheck(BaseModel):
    """Compliance check result."""
    id: Optional[int] = None
    file_path: str
    check_type: str
    is_compliant: bool
    violations: List[str] = Field(default_factory=list)
    score: float = 0.0
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)
    checked_at: datetime


class ProgressTracking(BaseModel):
    """Progress tracking metrics."""
    id: Optional[int] = None
    date: datetime
    tasks_started: int = 0
    tasks_completed: int = 0
    tasks_blocked: int = 0
    velocity: float = 0.0
    agent_utilization: float = 0.0
    bottlenecks: List[str] = Field(default_factory=list)
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)


class QualityMetric(BaseModel):
    """Quality metric response."""
    id: Optional[int] = None
    metric_name: str
    value: float
    threshold: float
    is_passing: bool
    file_path: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    measured_at: datetime


class IntegrationHealth(BaseModel):
    """Integration health status."""
    id: Optional[int] = None
    integration_point: str
    is_healthy: bool
    response_time: Optional[float] = None
    error_rate: float = 0.0
    last_error: Optional[str] = None
    dependencies: List[str] = Field(default_factory=list)
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)
    checked_at: datetime


class DailyReport(BaseModel):
    """Daily monitoring report."""
    id: Optional[int] = None
    report_date: datetime
    overall_status: MonitoringStatus
    compliance_score: float = 0.0
    progress_score: float = 0.0
    quality_score: float = 0.0
    integration_score: float = 0.0
    active_alerts: int = 0
    critical_issues: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class MonitoringDashboard(BaseModel):
    """Complete monitoring dashboard data."""
    overall_status: MonitoringStatus
    timestamp: datetime

    # System health overview
    compliance_status: MonitoringStatus
    progress_status: MonitoringStatus
    quality_status: MonitoringStatus
    integration_status: MonitoringStatus

    # Current metrics
    compliance_score: float
    progress_velocity: float
    quality_score: float
    integration_health_score: float

    # Active issues
    active_alerts: List[Alert]
    critical_alerts_count: int

    # Recent activity
    recent_metrics: List[MonitoringMetric]
    recent_progress: Optional[ProgressTracking]

    # Daily summary
    daily_summary: Optional[DailyReport]


class MonitoringConfig(BaseModel):
    """Monitoring configuration."""
    compliance_threshold: float = 0.8
    quality_threshold: float = 0.8
    velocity_threshold: float = 2.0  # tasks per day
    integration_response_threshold: float = 1000  # ms
    alert_cooldown_hours: int = 4
    daily_report_hour: int = 0  # UTC hour for daily reports


class SystemHealth(BaseModel):
    """System health overview."""
    status: MonitoringStatus
    uptime: float  # seconds
    agent_count: int
    active_tasks: int
    completed_tasks_today: int
    critical_alerts: int
    last_check: datetime