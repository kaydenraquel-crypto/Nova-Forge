"""Pydantic schemas for test orchestration API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .models import TestStatus, TestEnvironmentStatus


class TestSuiteCreate(BaseModel):
    """Schema for creating a test suite."""
    name: str = Field(..., description="Test suite name")
    description: Optional[str] = Field(None, description="Test suite description")
    tags: List[str] = Field(default_factory=list, description="Test suite tags")
    configuration: Dict[str, Any] = Field(default_factory=dict, description="Test suite configuration")
    test_cases: List[str] = Field(default_factory=list, description="List of test case identifiers")
    parallel_execution: bool = Field(default=False, description="Enable parallel test execution")
    timeout_seconds: int = Field(default=3600, description="Test suite timeout in seconds")
    retry_count: int = Field(default=0, description="Number of retry attempts")


class TestSuiteUpdate(BaseModel):
    """Schema for updating a test suite."""
    name: Optional[str] = Field(None, description="Test suite name")
    description: Optional[str] = Field(None, description="Test suite description")
    tags: Optional[List[str]] = Field(None, description="Test suite tags")
    configuration: Optional[Dict[str, Any]] = Field(None, description="Test suite configuration")
    test_cases: Optional[List[str]] = Field(None, description="List of test case identifiers")
    parallel_execution: Optional[bool] = Field(None, description="Enable parallel test execution")
    timeout_seconds: Optional[int] = Field(None, description="Test suite timeout in seconds")
    retry_count: Optional[int] = Field(None, description="Number of retry attempts")


class TestSuiteResponse(BaseModel):
    """Schema for test suite response."""
    id: int
    name: str
    description: Optional[str]
    tags: List[str]
    configuration: Dict[str, Any]
    test_cases: List[str]
    parallel_execution: bool
    timeout_seconds: int
    retry_count: int
    created_at: datetime
    updated_at: datetime


class TestEnvironmentCreate(BaseModel):
    """Schema for creating a test environment."""
    name: str = Field(..., description="Environment name")
    environment_type: str = Field(..., description="Environment type (docker, k8s, vm)")
    configuration: Dict[str, Any] = Field(default_factory=dict, description="Environment configuration")
    resource_limits: Dict[str, Any] = Field(default_factory=dict, description="Resource limits")
    health_check_url: Optional[str] = Field(None, description="Health check URL")
    env_metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class TestEnvironmentResponse(BaseModel):
    """Schema for test environment response."""
    id: int
    name: str
    environment_type: str
    configuration: Dict[str, Any]
    status: TestEnvironmentStatus
    resource_limits: Dict[str, Any]
    health_check_url: Optional[str]
    env_metadata: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
    destroyed_at: Optional[datetime]


class TestExecutionCreate(BaseModel):
    """Schema for creating a test execution."""
    test_suite_id: int = Field(..., description="Test suite ID to execute")
    environment_id: Optional[int] = Field(None, description="Test environment ID")
    configuration: Dict[str, Any] = Field(default_factory=dict, description="Execution configuration")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Test parameters")
    tags: List[str] = Field(default_factory=list, description="Execution tags")
    triggered_by: str = Field(default="manual", description="Trigger source")
    env_metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class TestExecutionResponse(BaseModel):
    """Schema for test execution response."""
    id: int
    execution_id: str
    test_suite_id: int
    environment_id: Optional[int]
    status: TestStatus
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_seconds: Optional[float]
    configuration: Dict[str, Any]
    parameters: Dict[str, Any]
    tags: List[str]
    retry_attempt: int
    parent_execution_id: Optional[str]
    triggered_by: str
    env_metadata: Dict[str, Any]
    created_at: datetime


class TestResultResponse(BaseModel):
    """Schema for test result response."""
    id: int
    execution_id: str
    test_case_name: str
    test_case_path: str
    status: TestStatus
    duration_seconds: Optional[float]
    error_message: Optional[str]
    stack_trace: Optional[str]
    output: Optional[str]
    assertions: List[Dict[str, Any]]
    metrics: Dict[str, Any]
    artifacts: List[Dict[str, Any]]
    tags: List[str]
    retry_attempt: int
    created_at: datetime


class TestReportCreate(BaseModel):
    """Schema for creating a test report."""
    execution_id: str = Field(..., description="Execution ID")
    report_type: str = Field(default="summary", description="Report type")
    format: str = Field(default="json", description="Report format")
    include_artifacts: bool = Field(default=False, description="Include test artifacts")
    include_metrics: bool = Field(default=True, description="Include test metrics")


class TestReportResponse(BaseModel):
    """Schema for test report response."""
    id: int
    execution_id: str
    report_type: str
    format: str
    content: str
    file_path: Optional[str]
    size_bytes: Optional[int]
    checksum: Optional[str]
    metrics: Dict[str, Any]
    env_metadata: Dict[str, Any]
    created_at: datetime


class TestExecutionSummary(BaseModel):
    """Schema for test execution summary."""
    execution_id: str
    test_suite_name: str
    status: TestStatus
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    error_tests: int
    success_rate: float
    duration_seconds: Optional[float]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


class TestMetricsResponse(BaseModel):
    """Schema for test metrics response."""
    execution_id: str
    metric_name: str
    metric_value: float
    metric_unit: str
    metric_type: str
    dimensions: Dict[str, Any]
    timestamp: datetime


class TestCoverageResponse(BaseModel):
    """Schema for test coverage response."""
    execution_id: str
    file_path: str
    coverage_type: str
    total_items: int
    covered_items: int
    coverage_percentage: float
    uncovered_lines: List[int]
    branch_coverage: Dict[str, Any]


class TestQueueStatus(BaseModel):
    """Schema for test queue status."""
    pending_count: int
    running_count: int
    completed_count: int
    failed_count: int
    queue_depth: int
    estimated_wait_time_seconds: Optional[int]


class TestExecutionFilter(BaseModel):
    """Schema for filtering test executions."""
    status: Optional[List[TestStatus]] = Field(None, description="Filter by status")
    test_suite_id: Optional[int] = Field(None, description="Filter by test suite")
    environment_id: Optional[int] = Field(None, description="Filter by environment")
    tags: Optional[List[str]] = Field(None, description="Filter by tags")
    start_date: Optional[datetime] = Field(None, description="Filter by start date")
    end_date: Optional[datetime] = Field(None, description="Filter by end date")
    triggered_by: Optional[str] = Field(None, description="Filter by trigger source")
    limit: int = Field(default=50, le=1000, description="Result limit")
    offset: int = Field(default=0, ge=0, description="Result offset")