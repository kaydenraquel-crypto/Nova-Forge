"""Test orchestration service implementation."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..persistence import ForgeSessionManager
from .models import (
    TestCoverageModel,
    TestEnvironmentModel,
    TestExecutionModel,
    TestMetricsModel,
    TestReportModel,
    TestResultModel,
    TestStatus,
    TestSuiteModel,
)
from .queue import TestExecutionQueue
from .executor import TestExecutor
from .schemas import (
    TestExecutionCreate,
    TestExecutionFilter,
    TestExecutionSummary,
    TestQueueStatus,
    TestSuiteCreate,
    TestSuiteUpdate,
)


class TestOrchestrationService:
    """Service for managing test orchestration operations."""

    def __init__(
        self,
        session_manager: ForgeSessionManager,
        execution_queue: TestExecutionQueue,
        executor: TestExecutor,
    ):
        self.session_manager = session_manager
        self.execution_queue = execution_queue
        self.executor = executor

    # Test Suite Management
    async def create_test_suite(self, suite_data: TestSuiteCreate) -> TestSuiteModel:
        """Create a new test suite."""
        with self.session_manager.get_session() as session:
            test_suite = TestSuiteModel(
                name=suite_data.name,
                description=suite_data.description,
                tags=suite_data.tags,
                configuration=suite_data.configuration,
                test_cases=suite_data.test_cases,
                parallel_execution=suite_data.parallel_execution,
                timeout_seconds=suite_data.timeout_seconds,
                retry_count=suite_data.retry_count,
            )
            session.add(test_suite)
            session.commit()
            session.refresh(test_suite)
            return test_suite

    async def get_test_suite(self, suite_id: int) -> Optional[TestSuiteModel]:
        """Get a test suite by ID."""
        with self.session_manager.get_session() as session:
            return session.get(TestSuiteModel, suite_id)

    async def list_test_suites(
        self, tags: Optional[List[str]] = None, limit: int = 50, offset: int = 0
    ) -> List[TestSuiteModel]:
        """List test suites with optional filtering."""
        with self.session_manager.get_session() as session:
            query = select(TestSuiteModel)

            if tags:
                # Filter by tags (assuming JSON contains operation)
                for tag in tags:
                    query = query.where(TestSuiteModel.tags.contains([tag]))

            query = query.offset(offset).limit(limit)
            result = session.execute(query)
            return result.scalars().all()

    async def update_test_suite(
        self, suite_id: int, update_data: TestSuiteUpdate
    ) -> Optional[TestSuiteModel]:
        """Update a test suite."""
        with self.session_manager.get_session() as session:
            test_suite = session.get(TestSuiteModel, suite_id)
            if not test_suite:
                return None

            update_dict = update_data.model_dump(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(test_suite, field, value)

            test_suite.updated_at = datetime.now(UTC)
            session.commit()
            session.refresh(test_suite)
            return test_suite

    async def delete_test_suite(self, suite_id: int) -> bool:
        """Delete a test suite."""
        with self.session_manager.get_session() as session:
            test_suite = session.get(TestSuiteModel, suite_id)
            if not test_suite:
                return False

            session.delete(test_suite)
            session.commit()
            return True

    # Test Environment Management
    async def create_test_environment(
        self,
        name: str,
        environment_type: str,
        configuration: Dict[str, Any],
        resource_limits: Optional[Dict[str, Any]] = None,
        health_check_url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TestEnvironmentModel:
        """Create a new test environment."""
        with self.session_manager.get_session() as session:
            environment = TestEnvironmentModel(
                name=name,
                environment_type=environment_type,
                configuration=configuration,
                resource_limits=resource_limits or {},
                health_check_url=health_check_url,
                metadata=metadata or {},
            )
            session.add(environment)
            session.commit()
            session.refresh(environment)

            # Start environment provisioning asynchronously
            asyncio.create_task(self._provision_environment(environment.id))

            return environment

    async def get_test_environment(self, environment_id: int) -> Optional[TestEnvironmentModel]:
        """Get a test environment by ID."""
        with self.session_manager.get_session() as session:
            return session.get(TestEnvironmentModel, environment_id)

    async def list_test_environments(
        self, environment_type: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> List[TestEnvironmentModel]:
        """List test environments with optional filtering."""
        with self.session_manager.get_session() as session:
            query = select(TestEnvironmentModel)

            if environment_type:
                query = query.where(TestEnvironmentModel.environment_type == environment_type)

            query = query.offset(offset).limit(limit)
            result = session.execute(query)
            return result.scalars().all()

    async def destroy_test_environment(self, environment_id: int) -> bool:
        """Destroy a test environment."""
        with self.session_manager.get_session() as session:
            environment = session.get(TestEnvironmentModel, environment_id)
            if not environment:
                return False

            # Start environment destruction asynchronously
            asyncio.create_task(self._destroy_environment(environment_id))

            return True

    # Test Execution Management
    async def create_test_execution(self, execution_data: TestExecutionCreate) -> TestExecutionModel:
        """Create a new test execution."""
        from sqlalchemy.exc import IntegrityError

        # Retry logic for UUID conflicts (extremely rare but possible)
        max_retries = 3
        for attempt in range(max_retries):
            execution_id = str(uuid.uuid4())

            try:
                with self.session_manager.get_session() as session:
                    execution = TestExecutionModel(
                        execution_id=execution_id,
                        test_suite_id=execution_data.test_suite_id,
                        environment_id=execution_data.environment_id,
                        configuration=execution_data.configuration,
                        parameters=execution_data.parameters,
                        tags=execution_data.tags,
                        triggered_by=execution_data.triggered_by,
                        env_metadata=execution_data.env_metadata,
                    )
                    session.add(execution)
                    session.commit()
                    session.refresh(execution)
                    break  # Success, exit retry loop
            except IntegrityError as e:
                if attempt == max_retries - 1:
                    # Final attempt failed, raise the error
                    raise RuntimeError(f"Failed to create unique test execution after {max_retries} attempts: {e}")
                # Retry with a new UUID
                continue

            # Queue the execution
            await self.execution_queue.enqueue(execution_id)

            return execution

    async def get_test_execution(self, execution_id: str) -> Optional[TestExecutionModel]:
        """Get a test execution by ID."""
        with self.session_manager.get_session() as session:
            query = select(TestExecutionModel).where(TestExecutionModel.execution_id == execution_id)
            result = session.execute(query)
            return result.scalar_one_or_none()

    async def list_test_executions(
        self, filters: TestExecutionFilter
    ) -> List[TestExecutionModel]:
        """List test executions with filtering."""
        with self.session_manager.get_session() as session:
            query = select(TestExecutionModel)

            conditions = []

            if filters.status:
                conditions.append(TestExecutionModel.status.in_(filters.status))

            if filters.test_suite_id:
                conditions.append(TestExecutionModel.test_suite_id == filters.test_suite_id)

            if filters.environment_id:
                conditions.append(TestExecutionModel.environment_id == filters.environment_id)

            if filters.start_date:
                conditions.append(TestExecutionModel.created_at >= filters.start_date)

            if filters.end_date:
                conditions.append(TestExecutionModel.created_at <= filters.end_date)

            if filters.triggered_by:
                conditions.append(TestExecutionModel.triggered_by == filters.triggered_by)

            if conditions:
                query = query.where(and_(*conditions))

            query = query.offset(filters.offset).limit(filters.limit)
            result = session.execute(query)
            return result.scalars().all()

    async def cancel_test_execution(self, execution_id: str) -> bool:
        """Cancel a test execution."""
        with self.session_manager.get_session() as session:
            execution = session.execute(
                select(TestExecutionModel).where(TestExecutionModel.execution_id == execution_id)
            ).scalar_one_or_none()

            if not execution:
                return False

            if execution.status in [TestStatus.PENDING, TestStatus.RUNNING]:
                execution.status = TestStatus.CANCELLED
                execution.completed_at = datetime.now(UTC)
                session.commit()

                # Remove from queue if pending
                await self.execution_queue.remove(execution_id)

                return True

            return False

    async def retry_test_execution(self, execution_id: str) -> Optional[TestExecutionModel]:
        """Retry a failed test execution."""
        with self.session_manager.get_session() as session:
            original_execution = session.execute(
                select(TestExecutionModel).where(TestExecutionModel.execution_id == execution_id)
            ).scalar_one_or_none()

            if not original_execution:
                return None

            if original_execution.status not in [TestStatus.FAILED, TestStatus.ERROR, TestStatus.CANCELLED]:
                return None

            # Create a new execution as a retry
            new_execution_id = str(uuid.uuid4())
            retry_execution = TestExecutionModel(
                execution_id=new_execution_id,
                test_suite_id=original_execution.test_suite_id,
                environment_id=original_execution.environment_id,
                configuration=original_execution.configuration,
                parameters=original_execution.parameters,
                tags=original_execution.tags,
                retry_attempt=original_execution.retry_attempt + 1,
                parent_execution_id=execution_id,
                triggered_by=original_execution.triggered_by,
                env_metadata=original_execution.env_metadata,
            )
            session.add(retry_execution)
            session.commit()
            session.refresh(retry_execution)

            # Queue the retry execution
            await self.execution_queue.enqueue(new_execution_id)

            return retry_execution

    # Test Results Management
    async def get_test_results(self, execution_id: str) -> List[TestResultModel]:
        """Get test results for an execution."""
        with self.session_manager.get_session() as session:
            query = select(TestResultModel).where(TestResultModel.execution_id == execution_id)
            result = session.execute(query)
            return result.scalars().all()

    async def get_test_execution_summary(self, execution_id: str) -> Optional[TestExecutionSummary]:
        """Get summary statistics for a test execution."""
        with self.session_manager.get_session() as session:
            execution = session.execute(
                select(TestExecutionModel).where(TestExecutionModel.execution_id == execution_id)
            ).scalar_one_or_none()

            if not execution:
                return None

            # Get test suite name
            test_suite = session.get(TestSuiteModel, execution.test_suite_id)

            # Aggregate test results
            result_stats = session.execute(
                select(
                    TestResultModel.status,
                    func.count(TestResultModel.id).label("count")
                )
                .where(TestResultModel.execution_id == execution_id)
                .group_by(TestResultModel.status)
            ).all()

            stats = {status: 0 for status in TestStatus}
            for status, count in result_stats:
                stats[status] = count

            total_tests = sum(stats.values())
            success_rate = (stats[TestStatus.PASSED] / total_tests * 100) if total_tests > 0 else 0

            return TestExecutionSummary(
                execution_id=execution_id,
                test_suite_name=test_suite.name if test_suite else "Unknown",
                status=execution.status,
                total_tests=total_tests,
                passed_tests=stats[TestStatus.PASSED],
                failed_tests=stats[TestStatus.FAILED],
                skipped_tests=stats[TestStatus.SKIPPED],
                error_tests=stats[TestStatus.ERROR],
                success_rate=success_rate,
                duration_seconds=execution.duration_seconds,
                started_at=execution.started_at,
                completed_at=execution.completed_at,
            )

    # Queue Management
    async def get_queue_status(self) -> TestQueueStatus:
        """Get current test queue status."""
        return await self.execution_queue.get_status()

    # Metrics and Coverage
    async def get_test_metrics(self, execution_id: str) -> List[TestMetricsModel]:
        """Get test metrics for an execution."""
        with self.session_manager.get_session() as session:
            query = select(TestMetricsModel).where(TestMetricsModel.execution_id == execution_id)
            result = session.execute(query)
            return result.scalars().all()

    async def get_test_coverage(self, execution_id: str) -> List[TestCoverageModel]:
        """Get test coverage for an execution."""
        with self.session_manager.get_session() as session:
            query = select(TestCoverageModel).where(TestCoverageModel.execution_id == execution_id)
            result = session.execute(query)
            return result.scalars().all()

    # Reports
    async def generate_test_report(
        self,
        execution_id: str,
        report_type: str = "summary",
        format: str = "json",
        include_artifacts: bool = False,
        include_metrics: bool = True,
    ) -> TestReportModel:
        """Generate a test report for an execution."""
        # This would be implemented with actual report generation logic
        # For now, return a placeholder implementation
        with self.session_manager.get_session() as session:
            report = TestReportModel(
                execution_id=execution_id,
                report_type=report_type,
                format=format,
                content=f"Report for execution {execution_id}",  # Placeholder
                metrics={"generated": True},
                metadata={"include_artifacts": include_artifacts, "include_metrics": include_metrics},
            )
            session.add(report)
            session.commit()
            session.refresh(report)
            return report

    # Private methods
    async def _provision_environment(self, environment_id: int) -> None:
        """Provision a test environment (async background task)."""
        # This would contain actual environment provisioning logic
        # For now, just simulate the process
        await asyncio.sleep(1)  # Simulate provisioning time

        with self.session_manager.get_session() as session:
            environment = session.get(TestEnvironmentModel, environment_id)
            if environment:
                environment.status = "active"
                session.commit()

    async def _destroy_environment(self, environment_id: int) -> None:
        """Destroy a test environment (async background task)."""
        # This would contain actual environment destruction logic
        # For now, just simulate the process
        await asyncio.sleep(1)  # Simulate destruction time

        with self.session_manager.get_session() as session:
            environment = session.get(TestEnvironmentModel, environment_id)
            if environment:
                environment.status = "destroyed"
                environment.destroyed_at = datetime.now(UTC)
                session.commit()