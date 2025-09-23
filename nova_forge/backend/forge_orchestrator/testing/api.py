"""FastAPI routes for test orchestration service."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError

from ..forge_orchestrator.persistence import ForgeSessionManager
from .executor import TestExecutor
from .models import (
    TestEnvironmentModel,
    TestExecutionModel,
    TestResultModel,
    TestReportModel,
    TestSuiteModel,
)
from .queue import TestExecutionQueue
from .schemas import (
    TestEnvironmentCreate,
    TestEnvironmentResponse,
    TestExecutionCreate,
    TestExecutionFilter,
    TestExecutionResponse,
    TestExecutionSummary,
    TestQueueStatus,
    TestReportCreate,
    TestReportResponse,
    TestResultResponse,
    TestSuiteCreate,
    TestSuiteResponse,
    TestSuiteUpdate,
    TestMetricsResponse,
    TestCoverageResponse,
)
from .service import TestOrchestrationService
from .dependencies import get_test_service

router = APIRouter(prefix="/testing", tags=["Test Orchestration"])




# Test Suite Management
@router.post("/suites", response_model=TestSuiteResponse, status_code=status.HTTP_201_CREATED)
async def create_test_suite(
    suite_data: TestSuiteCreate,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestSuiteResponse:
    """Create a new test suite."""
    try:
        test_suite = await test_service.create_test_suite(suite_data)
        return TestSuiteResponse(
            id=test_suite.id,
            name=test_suite.name,
            description=test_suite.description,
            tags=test_suite.tags,
            configuration=test_suite.configuration,
            test_cases=test_suite.test_cases,
            parallel_execution=test_suite.parallel_execution,
            timeout_seconds=test_suite.timeout_seconds,
            retry_count=test_suite.retry_count,
            created_at=test_suite.created_at,
            updated_at=test_suite.updated_at,
        )
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Test suite with this name already exists"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create test suite: {str(e)}"
        )


@router.get("/suites/{suite_id}", response_model=TestSuiteResponse)
async def get_test_suite(
    suite_id: int,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestSuiteResponse:
    """Get a test suite by ID."""
    test_suite = await test_service.get_test_suite(suite_id)
    if not test_suite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test suite not found"
        )

    return TestSuiteResponse(
        id=test_suite.id,
        name=test_suite.name,
        description=test_suite.description,
        tags=test_suite.tags,
        configuration=test_suite.configuration,
        test_cases=test_suite.test_cases,
        parallel_execution=test_suite.parallel_execution,
        timeout_seconds=test_suite.timeout_seconds,
        retry_count=test_suite.retry_count,
        created_at=test_suite.created_at,
        updated_at=test_suite.updated_at,
    )


@router.get("/suites", response_model=List[TestSuiteResponse])
async def list_test_suites(
    tags: Optional[List[str]] = Query(None, description="Filter by tags"),
    limit: int = Query(50, le=1000, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> List[TestSuiteResponse]:
    """List test suites with optional filtering."""
    test_suites = await test_service.list_test_suites(tags=tags, limit=limit, offset=offset)

    return [
        TestSuiteResponse(
            id=suite.id,
            name=suite.name,
            description=suite.description,
            tags=suite.tags,
            configuration=suite.configuration,
            test_cases=suite.test_cases,
            parallel_execution=suite.parallel_execution,
            timeout_seconds=suite.timeout_seconds,
            retry_count=suite.retry_count,
            created_at=suite.created_at,
            updated_at=suite.updated_at,
        )
        for suite in test_suites
    ]


@router.put("/suites/{suite_id}", response_model=TestSuiteResponse)
async def update_test_suite(
    suite_id: int,
    update_data: TestSuiteUpdate,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestSuiteResponse:
    """Update a test suite."""
    test_suite = await test_service.update_test_suite(suite_id, update_data)
    if not test_suite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test suite not found"
        )

    return TestSuiteResponse(
        id=test_suite.id,
        name=test_suite.name,
        description=test_suite.description,
        tags=test_suite.tags,
        configuration=test_suite.configuration,
        test_cases=test_suite.test_cases,
        parallel_execution=test_suite.parallel_execution,
        timeout_seconds=test_suite.timeout_seconds,
        retry_count=test_suite.retry_count,
        created_at=test_suite.created_at,
        updated_at=test_suite.updated_at,
    )


@router.delete("/suites/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_suite(
    suite_id: int,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> None:
    """Delete a test suite."""
    success = await test_service.delete_test_suite(suite_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test suite not found"
        )


# Test Environment Management
@router.post("/environments", response_model=TestEnvironmentResponse, status_code=status.HTTP_201_CREATED)
async def create_test_environment(
    env_data: TestEnvironmentCreate,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestEnvironmentResponse:
    """Create a new test environment."""
    try:
        environment = await test_service.create_test_environment(
            name=env_data.name,
            environment_type=env_data.environment_type,
            configuration=env_data.configuration,
            resource_limits=env_data.resource_limits,
            health_check_url=env_data.health_check_url,
            env_metadata=env_data.metadata,
        )

        return TestEnvironmentResponse(
            id=environment.id,
            name=environment.name,
            environment_type=environment.environment_type,
            configuration=environment.configuration,
            status=environment.status,
            resource_limits=environment.resource_limits,
            health_check_url=environment.health_check_url,
            env_metadata=environment.env_metadata,
            created_at=environment.created_at,
            updated_at=environment.updated_at,
            destroyed_at=environment.destroyed_at,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create test environment: {str(e)}"
        )


@router.get("/environments/{environment_id}", response_model=TestEnvironmentResponse)
async def get_test_environment(
    environment_id: int,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestEnvironmentResponse:
    """Get a test environment by ID."""
    environment = await test_service.get_test_environment(environment_id)
    if not environment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test environment not found"
        )

    return TestEnvironmentResponse(
        id=environment.id,
        name=environment.name,
        environment_type=environment.environment_type,
        configuration=environment.configuration,
        status=environment.status,
        resource_limits=environment.resource_limits,
        health_check_url=environment.health_check_url,
        env_metadata=environment.env_metadata,
        created_at=environment.created_at,
        updated_at=environment.updated_at,
        destroyed_at=environment.destroyed_at,
    )


@router.get("/environments", response_model=List[TestEnvironmentResponse])
async def list_test_environments(
    environment_type: Optional[str] = Query(None, description="Filter by environment type"),
    limit: int = Query(50, le=1000, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> List[TestEnvironmentResponse]:
    """List test environments with optional filtering."""
    environments = await test_service.list_test_environments(
        environment_type=environment_type, limit=limit, offset=offset
    )

    return [
        TestEnvironmentResponse(
            id=env.id,
            name=env.name,
            environment_type=env.environment_type,
            configuration=env.configuration,
            status=env.status,
            resource_limits=env.resource_limits,
            health_check_url=env.health_check_url,
            env_metadata=env.metadata,
            created_at=env.created_at,
            updated_at=env.updated_at,
            destroyed_at=env.destroyed_at,
        )
        for env in environments
    ]


@router.delete("/environments/{environment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_test_environment(
    environment_id: int,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> None:
    """Destroy a test environment."""
    success = await test_service.destroy_test_environment(environment_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test environment not found"
        )


# Test Execution Management
@router.post("/executions", response_model=TestExecutionResponse, status_code=status.HTTP_201_CREATED)
async def create_test_execution(
    execution_data: TestExecutionCreate,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestExecutionResponse:
    """Create a new test execution."""
    try:
        execution = await test_service.create_test_execution(execution_data)

        return TestExecutionResponse(
            id=execution.id,
            execution_id=execution.execution_id,
            test_suite_id=execution.test_suite_id,
            environment_id=execution.environment_id,
            status=execution.status,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            duration_seconds=execution.duration_seconds,
            configuration=execution.configuration,
            parameters=execution.parameters,
            tags=execution.tags,
            retry_attempt=execution.retry_attempt,
            parent_execution_id=execution.parent_execution_id,
            triggered_by=execution.triggered_by,
            env_metadata=execution.env_metadata,
            created_at=execution.created_at,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create test execution: {str(e)}"
        )


@router.get("/executions/{execution_id}", response_model=TestExecutionResponse)
async def get_test_execution(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestExecutionResponse:
    """Get a test execution by ID."""
    execution = await test_service.get_test_execution(execution_id)
    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test execution not found"
        )

    return TestExecutionResponse(
        id=execution.id,
        execution_id=execution.execution_id,
        test_suite_id=execution.test_suite_id,
        environment_id=execution.environment_id,
        status=execution.status,
        started_at=execution.started_at,
        completed_at=execution.completed_at,
        duration_seconds=execution.duration_seconds,
        configuration=execution.configuration,
        parameters=execution.parameters,
        tags=execution.tags,
        retry_attempt=execution.retry_attempt,
        parent_execution_id=execution.parent_execution_id,
        triggered_by=execution.triggered_by,
        env_metadata=execution.env_metadata,
        created_at=execution.created_at,
    )


@router.get("/executions", response_model=List[TestExecutionResponse])
async def list_test_executions(
    filters: TestExecutionFilter = Depends(),
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> List[TestExecutionResponse]:
    """List test executions with filtering."""
    executions = await test_service.list_test_executions(filters)

    return [
        TestExecutionResponse(
            id=execution.id,
            execution_id=execution.execution_id,
            test_suite_id=execution.test_suite_id,
            environment_id=execution.environment_id,
            status=execution.status,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            duration_seconds=execution.duration_seconds,
            configuration=execution.configuration,
            parameters=execution.parameters,
            tags=execution.tags,
            retry_attempt=execution.retry_attempt,
            parent_execution_id=execution.parent_execution_id,
            triggered_by=execution.triggered_by,
            env_metadata=execution.env_metadata,
            created_at=execution.created_at,
        )
        for execution in executions
    ]


@router.post("/executions/{execution_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_test_execution(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> None:
    """Cancel a test execution."""
    success = await test_service.cancel_test_execution(execution_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test execution not found or cannot be cancelled"
        )


@router.post("/executions/{execution_id}/retry", response_model=TestExecutionResponse)
async def retry_test_execution(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestExecutionResponse:
    """Retry a failed test execution."""
    retry_execution = await test_service.retry_test_execution(execution_id)
    if not retry_execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test execution not found or cannot be retried"
        )

    return TestExecutionResponse(
        id=retry_execution.id,
        execution_id=retry_execution.execution_id,
        test_suite_id=retry_execution.test_suite_id,
        environment_id=retry_execution.environment_id,
        status=retry_execution.status,
        started_at=retry_execution.started_at,
        completed_at=retry_execution.completed_at,
        duration_seconds=retry_execution.duration_seconds,
        configuration=retry_execution.configuration,
        parameters=retry_execution.parameters,
        tags=retry_execution.tags,
        retry_attempt=retry_execution.retry_attempt,
        parent_execution_id=retry_execution.parent_execution_id,
        triggered_by=retry_execution.triggered_by,
        env_metadata=retry_execution.env_metadata,
        created_at=retry_execution.created_at,
    )


# Test Results and Reporting
@router.get("/executions/{execution_id}/results", response_model=List[TestResultResponse])
async def get_test_results(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> List[TestResultResponse]:
    """Get test results for an execution."""
    results = await test_service.get_test_results(execution_id)

    return [
        TestResultResponse(
            id=result.id,
            execution_id=result.execution_id,
            test_case_name=result.test_case_name,
            test_case_path=result.test_case_path,
            status=result.status,
            duration_seconds=result.duration_seconds,
            error_message=result.error_message,
            stack_trace=result.stack_trace,
            output=result.output,
            assertions=result.assertions,
            metrics=result.metrics,
            artifacts=result.artifacts,
            tags=result.tags,
            retry_attempt=result.retry_attempt,
            created_at=result.created_at,
        )
        for result in results
    ]


@router.get("/executions/{execution_id}/summary", response_model=TestExecutionSummary)
async def get_test_execution_summary(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestExecutionSummary:
    """Get summary statistics for a test execution."""
    summary = await test_service.get_test_execution_summary(execution_id)
    if not summary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test execution not found"
        )

    return summary


@router.get("/executions/{execution_id}/metrics", response_model=List[TestMetricsResponse])
async def get_test_metrics(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> List[TestMetricsResponse]:
    """Get test metrics for an execution."""
    metrics = await test_service.get_test_metrics(execution_id)

    return [
        TestMetricsResponse(
            execution_id=metric.execution_id,
            metric_name=metric.metric_name,
            metric_value=metric.metric_value,
            metric_unit=metric.metric_unit,
            metric_type=metric.metric_type,
            dimensions=metric.dimensions,
            timestamp=metric.timestamp,
        )
        for metric in metrics
    ]


@router.get("/executions/{execution_id}/coverage", response_model=List[TestCoverageResponse])
async def get_test_coverage(
    execution_id: str,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> List[TestCoverageResponse]:
    """Get test coverage for an execution."""
    coverage = await test_service.get_test_coverage(execution_id)

    return [
        TestCoverageResponse(
            execution_id=cov.execution_id,
            file_path=cov.file_path,
            coverage_type=cov.coverage_type,
            total_items=cov.total_items,
            covered_items=cov.covered_items,
            coverage_percentage=cov.coverage_percentage,
            uncovered_lines=cov.uncovered_lines,
            branch_coverage=cov.branch_coverage,
        )
        for cov in coverage
    ]


@router.post("/executions/{execution_id}/reports", response_model=TestReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_test_report(
    execution_id: str,
    report_data: TestReportCreate,
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestReportResponse:
    """Generate a test report for an execution."""
    try:
        report = await test_service.generate_test_report(
            execution_id=report_data.execution_id,
            report_type=report_data.report_type,
            format=report_data.format,
            include_artifacts=report_data.include_artifacts,
            include_metrics=report_data.include_metrics,
        )

        return TestReportResponse(
            id=report.id,
            execution_id=report.execution_id,
            report_type=report.report_type,
            format=report.format,
            content=report.content,
            file_path=report.file_path,
            size_bytes=report.size_bytes,
            checksum=report.checksum,
            metrics=report.metrics,
            env_metadata=report.env_metadata,
            created_at=report.created_at,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate test report: {str(e)}"
        )


# Queue Management
@router.get("/queue/status", response_model=TestQueueStatus)
async def get_queue_status(
    test_service: TestOrchestrationService = Depends(get_test_service),
) -> TestQueueStatus:
    """Get current test queue status."""
    return await test_service.get_queue_status()


# Health Check
@router.get("/health")
async def health_check() -> dict:
    """Test orchestration service health check."""
    return {
        "service": "test_orchestration",
        "status": "healthy",
        "version": "1.0.0",
    }