"""Test orchestration API routes for Nova Forge."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from ...forge_orchestrator.persistence.database import get_session
from ..models import TestSuiteModel, TestExecutionModel, TestStatus, TestEnvironmentModel
from ..schemas import (
    TestSuiteCreate,
    TestSuiteResponse,
    TestExecutionCreate,
    TestExecutionResponse,
    TestEnvironmentCreate,
    TestEnvironmentResponse,
    TestOrchestrationConfig,
)
from ..services.test_orchestrator import TestOrchestrator
from ..dependencies import get_test_orchestrator

logger = logging.getLogger("nova_forge.testing.api")

router = APIRouter(prefix="/api/v1/testing", tags=["testing", "orchestration"])


@router.post("/suites", response_model=TestSuiteResponse)
async def create_test_suite(
    suite_data: TestSuiteCreate,
    session: Session = Depends(get_session)
) -> TestSuiteResponse:
    """Create a new test suite."""
    try:
        suite = TestSuiteModel(
            name=suite_data.name,
            description=suite_data.description,
            tags=suite_data.tags,
            configuration=suite_data.configuration,
            test_cases=suite_data.test_cases,
            parallel_execution=suite_data.parallel_execution,
            timeout_seconds=suite_data.timeout_seconds,
            retry_count=suite_data.retry_count,
        )

        session.add(suite)
        session.commit()
        session.refresh(suite)

        return TestSuiteResponse.from_orm(suite)

    except Exception as e:
        logger.error(f"Failed to create test suite: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create test suite: {str(e)}")


@router.get("/suites", response_model=List[TestSuiteResponse])
async def list_test_suites(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    tags: Optional[List[str]] = Query(None),
    session: Session = Depends(get_session)
) -> List[TestSuiteResponse]:
    """List test suites with optional filtering."""
    try:
        query = session.query(TestSuiteModel)

        # Filter by tags if provided
        if tags:
            # This would need to be implemented based on your JSON column querying strategy
            pass

        suites = query.offset(skip).limit(limit).all()
        return [TestSuiteResponse.from_orm(suite) for suite in suites]

    except Exception as e:
        logger.error(f"Failed to list test suites: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list test suites: {str(e)}")


@router.get("/suites/{suite_id}", response_model=TestSuiteResponse)
async def get_test_suite(
    suite_id: int,
    session: Session = Depends(get_session)
) -> TestSuiteResponse:
    """Get a specific test suite."""
    try:
        suite = session.query(TestSuiteModel).filter(TestSuiteModel.id == suite_id).first()
        if not suite:
            raise HTTPException(status_code=404, detail="Test suite not found")

        return TestSuiteResponse.from_orm(suite)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get test suite: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get test suite: {str(e)}")


@router.post("/environments", response_model=TestEnvironmentResponse)
async def create_test_environment(
    env_data: TestEnvironmentCreate,
    session: Session = Depends(get_session),
    orchestrator: TestOrchestrator = Depends(get_test_orchestrator)
) -> TestEnvironmentResponse:
    """Create a new test environment."""
    try:
        environment = TestEnvironmentModel(
            name=env_data.name,
            environment_type=env_data.environment_type,
            configuration=env_data.configuration,
            resource_limits=env_data.resource_limits,
            health_check_url=env_data.health_check_url,
            env_metadata=env_data.metadata,
        )

        session.add(environment)
        session.commit()
        session.refresh(environment)

        # Start environment provisioning
        await orchestrator.provision_environment(environment.id)

        return TestEnvironmentResponse.from_orm(environment)

    except Exception as e:
        logger.error(f"Failed to create test environment: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create test environment: {str(e)}")


@router.get("/environments", response_model=List[TestEnvironmentResponse])
async def list_test_environments(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    environment_type: Optional[str] = Query(None),
    session: Session = Depends(get_session)
) -> List[TestEnvironmentResponse]:
    """List test environments with optional filtering."""
    try:
        query = session.query(TestEnvironmentModel)

        if environment_type:
            query = query.filter(TestEnvironmentModel.environment_type == environment_type)

        environments = query.offset(skip).limit(limit).all()
        return [TestEnvironmentResponse.from_orm(env) for env in environments]

    except Exception as e:
        logger.error(f"Failed to list test environments: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list test environments: {str(e)}")


@router.post("/executions", response_model=TestExecutionResponse)
async def start_test_execution(
    execution_data: TestExecutionCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    orchestrator: TestOrchestrator = Depends(get_test_orchestrator)
) -> TestExecutionResponse:
    """Start a new test execution."""
    try:
        execution_id = str(uuid4())

        execution = TestExecutionModel(
            execution_id=execution_id,
            test_suite_id=execution_data.test_suite_id,
            environment_id=execution_data.environment_id,
            status=TestStatus.PENDING,
            configuration=execution_data.configuration,
            parameters=execution_data.parameters,
            tags=execution_data.tags,
            triggered_by=execution_data.triggered_by or "api",
            env_metadata=execution_data.metadata,
        )

        session.add(execution)
        session.commit()
        session.refresh(execution)

        # Start execution in background
        background_tasks.add_task(
            orchestrator.execute_test_suite,
            execution_id,
            execution_data.test_suite_id,
            execution_data.environment_id
        )

        return TestExecutionResponse.from_orm(execution)

    except Exception as e:
        logger.error(f"Failed to start test execution: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start test execution: {str(e)}")


@router.get("/executions", response_model=List[TestExecutionResponse])
async def list_test_executions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[TestStatus] = Query(None),
    test_suite_id: Optional[int] = Query(None),
    environment_id: Optional[int] = Query(None),
    session: Session = Depends(get_session)
) -> List[TestExecutionResponse]:
    """List test executions with optional filtering."""
    try:
        query = session.query(TestExecutionModel)

        if status:
            query = query.filter(TestExecutionModel.status == status)
        if test_suite_id:
            query = query.filter(TestExecutionModel.test_suite_id == test_suite_id)
        if environment_id:
            query = query.filter(TestExecutionModel.environment_id == environment_id)

        executions = query.order_by(TestExecutionModel.created_at.desc()).offset(skip).limit(limit).all()
        return [TestExecutionResponse.from_orm(execution) for execution in executions]

    except Exception as e:
        logger.error(f"Failed to list test executions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list test executions: {str(e)}")


@router.get("/executions/{execution_id}", response_model=TestExecutionResponse)
async def get_test_execution(
    execution_id: str,
    session: Session = Depends(get_session)
) -> TestExecutionResponse:
    """Get a specific test execution."""
    try:
        execution = session.query(TestExecutionModel).filter(
            TestExecutionModel.execution_id == execution_id
        ).first()

        if not execution:
            raise HTTPException(status_code=404, detail="Test execution not found")

        return TestExecutionResponse.from_orm(execution)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get test execution: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get test execution: {str(e)}")


@router.post("/executions/{execution_id}/cancel")
async def cancel_test_execution(
    execution_id: str,
    session: Session = Depends(get_session),
    orchestrator: TestOrchestrator = Depends(get_test_orchestrator)
) -> Dict[str, Any]:
    """Cancel a running test execution."""
    try:
        execution = session.query(TestExecutionModel).filter(
            TestExecutionModel.execution_id == execution_id
        ).first()

        if not execution:
            raise HTTPException(status_code=404, detail="Test execution not found")

        if execution.status not in [TestStatus.PENDING, TestStatus.RUNNING]:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot cancel execution in status: {execution.status}"
            )

        # Cancel the execution
        await orchestrator.cancel_execution(execution_id)

        # Update status
        execution.status = TestStatus.CANCELLED
        session.commit()

        return {"status": "cancelled", "execution_id": execution_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel test execution: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel test execution: {str(e)}")


@router.get("/executions/{execution_id}/results")
async def get_execution_results(
    execution_id: str,
    session: Session = Depends(get_session),
    orchestrator: TestOrchestrator = Depends(get_test_orchestrator)
) -> Dict[str, Any]:
    """Get detailed results for a test execution."""
    try:
        execution = session.query(TestExecutionModel).filter(
            TestExecutionModel.execution_id == execution_id
        ).first()

        if not execution:
            raise HTTPException(status_code=404, detail="Test execution not found")

        # Get detailed results from orchestrator
        results = await orchestrator.get_execution_results(execution_id)

        return {
            "execution_id": execution_id,
            "status": execution.status,
            "results": results,
            "summary": {
                "total_tests": results.get("total_tests", 0),
                "passed": results.get("passed", 0),
                "failed": results.get("failed", 0),
                "skipped": results.get("skipped", 0),
                "duration": results.get("duration", 0),
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get execution results: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get execution results: {str(e)}")


@router.post("/orchestration/configure")
async def configure_orchestration(
    config: TestOrchestrationConfig,
    orchestrator: TestOrchestrator = Depends(get_test_orchestrator)
) -> Dict[str, Any]:
    """Configure test orchestration settings."""
    try:
        await orchestrator.update_configuration(config.dict())

        return {
            "status": "configured",
            "configuration": config.dict(),
            "timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Failed to configure orchestration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to configure orchestration: {str(e)}")


@router.get("/orchestration/status")
async def get_orchestration_status(
    orchestrator: TestOrchestrator = Depends(get_test_orchestrator)
) -> Dict[str, Any]:
    """Get current orchestration status."""
    try:
        status = await orchestrator.get_status()

        return {
            "orchestrator_status": status,
            "timestamp": "2025-09-22T17:45:00Z"  # Would use actual timestamp
        }

    except Exception as e:
        logger.error(f"Failed to get orchestration status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get orchestration status: {str(e)}")


@router.get("/metrics/dashboard")
async def get_testing_metrics_dashboard(
    days: int = Query(30, ge=1, le=90),
    session: Session = Depends(get_session)
) -> Dict[str, Any]:
    """Get testing metrics for dashboard."""
    try:
        # This would typically aggregate data from test executions and results
        # For now, return a structured response for the dashboard

        return {
            "time_period": f"last_{days}_days",
            "summary": {
                "total_executions": 125,  # Would query from database
                "success_rate": 0.892,
                "average_duration": 342.5,
                "total_test_cases": 1456,
            },
            "trends": {
                "execution_count_trend": "increasing",
                "success_rate_trend": "stable",
                "duration_trend": "decreasing",
            },
            "top_failing_tests": [
                {"test_name": "integration_test_auth", "failure_count": 8},
                {"test_name": "load_test_api", "failure_count": 5},
            ],
            "environment_usage": {
                "docker": 0.65,
                "kubernetes": 0.25,
                "vm": 0.10,
            },
        }

    except Exception as e:
        logger.error(f"Failed to get testing metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get testing metrics: {str(e)}")


# Include the router in the main app
__all__ = ["router"]