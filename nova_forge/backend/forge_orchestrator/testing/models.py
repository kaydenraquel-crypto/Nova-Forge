"""Database models for test orchestration service."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, JSON, Text
from sqlmodel import Field, SQLModel


class TestStatus(str, Enum):
    """Test execution status."""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"
    CANCELLED = "cancelled"


class TestEnvironmentStatus(str, Enum):
    """Test environment status."""
    CREATING = "creating"
    ACTIVE = "active"
    DESTROYING = "destroying"
    DESTROYED = "destroyed"
    ERROR = "error"


class TestSuiteModel(SQLModel, table=True):
    """Test suite definition."""

    __tablename__ = "test_suites"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    configuration: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    test_cases: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    parallel_execution: bool = Field(default=False)
    timeout_seconds: int = Field(default=3600)
    retry_count: int = Field(default=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TestEnvironmentModel(SQLModel, table=True):
    """Test environment configuration and status."""

    __tablename__ = "test_environments"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    environment_type: str = Field(index=True)  # docker, k8s, vm, etc.
    configuration: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    status: TestEnvironmentStatus = Field(default=TestEnvironmentStatus.CREATING, index=True)
    resource_limits: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    health_check_url: Optional[str] = None
    env_metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column("metadata", JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    destroyed_at: Optional[datetime] = None


class TestExecutionModel(SQLModel, table=True):
    """Test execution instance."""

    __tablename__ = "test_executions"

    id: Optional[int] = Field(default=None, primary_key=True)
    execution_id: str = Field(unique=True, index=True)
    test_suite_id: int = Field(foreign_key="test_suites.id", index=True)
    environment_id: Optional[int] = Field(default=None, foreign_key="test_environments.id", index=True)
    status: TestStatus = Field(default=TestStatus.PENDING, index=True)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    configuration: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    parameters: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    retry_attempt: int = Field(default=0)
    parent_execution_id: Optional[str] = Field(default=None, index=True)
    triggered_by: str = Field(default="manual")  # manual, scheduled, webhook, etc.
    env_metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column("metadata", JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TestResultModel(SQLModel, table=True):
    """Individual test case result."""

    __tablename__ = "test_results"

    id: Optional[int] = Field(default=None, primary_key=True)
    execution_id: str = Field(foreign_key="test_executions.execution_id", index=True)
    test_case_name: str = Field(index=True)
    test_case_path: str
    status: TestStatus = Field(index=True)
    duration_seconds: Optional[float] = None
    error_message: Optional[str] = Field(default=None, sa_column=Column(Text))
    stack_trace: Optional[str] = Field(default=None, sa_column=Column(Text))
    output: Optional[str] = Field(default=None, sa_column=Column(Text))
    assertions: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    metrics: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    artifacts: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    retry_attempt: int = Field(default=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TestReportModel(SQLModel, table=True):
    """Test execution report."""

    __tablename__ = "test_reports"

    id: Optional[int] = Field(default=None, primary_key=True)
    execution_id: str = Field(foreign_key="test_executions.execution_id", index=True)
    report_type: str = Field(default="summary", index=True)  # summary, detailed, junit, allure
    format: str = Field(default="json")  # json, xml, html, pdf
    content: str = Field(sa_column=Column(Text))
    file_path: Optional[str] = None
    size_bytes: Optional[int] = None
    checksum: Optional[str] = None
    metrics: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    env_metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column("metadata", JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TestMetricsModel(SQLModel, table=True):
    """Test execution metrics and analytics."""

    __tablename__ = "test_metrics"

    id: Optional[int] = Field(default=None, primary_key=True)
    execution_id: str = Field(foreign_key="test_executions.execution_id", index=True)
    metric_name: str = Field(index=True)
    metric_value: float
    metric_unit: str
    metric_type: str = Field(index=True)  # counter, gauge, histogram, timer
    dimensions: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TestCoverageModel(SQLModel, table=True):
    """Test coverage tracking."""

    __tablename__ = "test_coverage"

    id: Optional[int] = Field(default=None, primary_key=True)
    execution_id: str = Field(foreign_key="test_executions.execution_id", index=True)
    file_path: str = Field(index=True)
    coverage_type: str = Field(default="line", index=True)  # line, branch, function
    total_items: int
    covered_items: int
    coverage_percentage: float
    uncovered_lines: List[int] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    branch_coverage: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))