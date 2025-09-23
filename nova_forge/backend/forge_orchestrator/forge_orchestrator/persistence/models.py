"""Database models for Nova Forge persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel

# Import monitoring models to ensure they're registered
from .monitoring_models import (
    MonitoringMetricModel,
    AlertModel,
    ComplianceCheckModel,
    ProgressTrackingModel,
    QualityMetricModel,
    IntegrationHealthModel,
    DailyReportModel,
)

# Import test orchestration models to ensure they're registered
try:
    from ...testing.models import (
        TestSuiteModel,
        TestEnvironmentModel,
        TestExecutionModel,
        TestResultModel,
        TestReportModel,
        TestMetricsModel,
        TestCoverageModel,
    )
except ImportError:
    # Test orchestration models not available
    pass


class TaskModel(SQLModel, table=True):
    """Persistent representation of orchestration tasks."""

    __tablename__ = "forge_tasks"

    task_id: str = Field(primary_key=True, index=True)
    description: str
    required_capabilities: List[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    metadata_json: Dict[str, Any] = Field(
        default_factory=dict, sa_column=Column("metadata", JSON, nullable=False)
    )
    status: str = Field(default="pending", index=True)
    last_run_id: Optional[str] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ForgeRunModel(SQLModel, table=True):
    """Stored execution outcomes for planner->builder runs."""

    __tablename__ = "forge_runs"

    run_id: str = Field(primary_key=True, index=True)
    task_id: str = Field(index=True)
    plan: str
    build_summary: str
    log: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    status: str = Field(index=True)
    thread_id: Optional[str] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LangGraphCheckpointModel(SQLModel, table=True):
    """Persists LangGraph checkpoint state keyed by thread id."""

    __tablename__ = "forge_langgraph_checkpoints"

    id: Optional[int] = Field(default=None, primary_key=True)
    thread_id: str = Field(index=True)
    state: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)


class ConnectorRunModel(SQLModel, table=True):
    """Stores connector execution results."""

    __tablename__ = "forge_connector_runs"

    id: Optional[int] = Field(default=None, primary_key=True)
    task_id: str = Field(index=True)
    connector_name: str = Field(index=True)
    stage: str = Field(default="manual", index=True)
    action: str = Field(index=True)
    request_id: str
    status: str
    summary: str
    objective: str
    artifacts: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    log: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)