"""Test execution engine for running tests."""

from __future__ import annotations

import asyncio
import json
import logging
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select

from ..persistence import ForgeSessionManager
from .models import (
    TestEnvironmentModel,
    TestExecutionModel,
    TestResultModel,
    TestStatus,
    TestSuiteModel,
    TestMetricsModel,
    TestCoverageModel,
)

logger = logging.getLogger(__name__)


class TestExecutor:
    """Executes individual test suites and manages test results."""

    def __init__(self, session_manager: Optional[ForgeSessionManager] = None):
        self.session_manager = session_manager
        self._isolation_enabled = True
        self._timeout_buffer = 60  # Extra seconds beyond suite timeout

    async def execute(self, execution_id: str) -> bool:
        """Execute a test suite and record results."""
        if not self.session_manager:
            logger.error(f"No session manager available for execution {execution_id}")
            return False

        try:
            with self.session_manager.get_session() as session:
                # Get the execution record
                execution = session.execute(
                    select(TestExecutionModel).where(TestExecutionModel.execution_id == execution_id)
                ).scalar_one_or_none()

                if not execution:
                    logger.error(f"Test execution {execution_id} not found")
                    return False

                # Get the test suite
                test_suite = session.get(TestSuiteModel, execution.test_suite_id)
                if not test_suite:
                    logger.error(f"Test suite {execution.test_suite_id} not found for execution {execution_id}")
                    return False

                # Get the test environment if specified
                environment = None
                if execution.environment_id:
                    environment = session.get(TestEnvironmentModel, execution.environment_id)

                # Update execution status to running
                execution.status = TestStatus.RUNNING
                execution.started_at = datetime.now(UTC)
                session.commit()

                logger.info(f"Starting test execution {execution_id} for suite '{test_suite.name}'")

                # Execute the test suite
                success = await self._execute_test_suite(execution, test_suite, environment)

                # Update final execution status
                execution.completed_at = datetime.now(UTC)
                if execution.started_at:
                    execution.duration_seconds = (execution.completed_at - execution.started_at).total_seconds()

                if success:
                    execution.status = TestStatus.PASSED
                else:
                    execution.status = TestStatus.FAILED

                session.commit()

                logger.info(f"Completed test execution {execution_id} with status {execution.status}")
                return success

        except Exception as e:
            logger.error(f"Error executing test {execution_id}: {e}")

            # Update execution status to error
            try:
                with self.session_manager.get_session() as session:
                    execution = session.execute(
                        select(TestExecutionModel).where(TestExecutionModel.execution_id == execution_id)
                    ).scalar_one_or_none()

                    if execution:
                        execution.status = TestStatus.ERROR
                        execution.completed_at = datetime.now(UTC)
                        if execution.started_at:
                            execution.duration_seconds = (execution.completed_at - execution.started_at).total_seconds()
                        session.commit()
            except Exception as update_error:
                logger.error(f"Failed to update execution status: {update_error}")

            return False

    async def _execute_test_suite(
        self,
        execution: TestExecutionModel,
        test_suite: TestSuiteModel,
        environment: Optional[TestEnvironmentModel] = None,
    ) -> bool:
        """Execute a specific test suite."""
        if test_suite.parallel_execution:
            return await self._execute_parallel(execution, test_suite, environment)
        else:
            return await self._execute_sequential(execution, test_suite, environment)

    async def _execute_sequential(
        self,
        execution: TestExecutionModel,
        test_suite: TestSuiteModel,
        environment: Optional[TestEnvironmentModel] = None,
    ) -> bool:
        """Execute test cases sequentially."""
        overall_success = True

        for test_case in test_suite.test_cases:
            try:
                start_time = time.time()
                success, result_data = await self._execute_single_test(
                    test_case, execution, test_suite, environment
                )
                duration = time.time() - start_time

                # Record the test result
                await self._record_test_result(
                    execution.execution_id,
                    test_case,
                    success,
                    duration,
                    result_data,
                )

                if not success:
                    overall_success = False
                    # Continue with other tests even if one fails

            except Exception as e:
                logger.error(f"Error executing test case {test_case}: {e}")
                await self._record_test_result(
                    execution.execution_id,
                    test_case,
                    False,
                    0,
                    {"error": str(e), "status": "error"},
                )
                overall_success = False

        return overall_success

    async def _execute_parallel(
        self,
        execution: TestExecutionModel,
        test_suite: TestSuiteModel,
        environment: Optional[TestEnvironmentModel] = None,
    ) -> bool:
        """Execute test cases in parallel."""
        tasks = []

        for test_case in test_suite.test_cases:
            task = asyncio.create_task(
                self._execute_single_test_with_recording(
                    test_case, execution, test_suite, environment
                )
            )
            tasks.append(task)

        # Wait for all tests to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Check if all tests passed
        overall_success = True
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Test execution failed with exception: {result}")
                overall_success = False
            elif not result:
                overall_success = False

        return overall_success

    async def _execute_single_test_with_recording(
        self,
        test_case: str,
        execution: TestExecutionModel,
        test_suite: TestSuiteModel,
        environment: Optional[TestEnvironmentModel] = None,
    ) -> bool:
        """Execute a single test case and record the result."""
        try:
            start_time = time.time()
            success, result_data = await self._execute_single_test(
                test_case, execution, test_suite, environment
            )
            duration = time.time() - start_time

            await self._record_test_result(
                execution.execution_id,
                test_case,
                success,
                duration,
                result_data,
            )

            return success

        except Exception as e:
            logger.error(f"Error executing test case {test_case}: {e}")
            await self._record_test_result(
                execution.execution_id,
                test_case,
                False,
                0,
                {"error": str(e), "status": "error"},
            )
            return False

    async def _execute_single_test(
        self,
        test_case: str,
        execution: TestExecutionModel,
        test_suite: TestSuiteModel,
        environment: Optional[TestEnvironmentModel] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Execute a single test case."""
        logger.info(f"Executing test case: {test_case}")

        # Prepare test environment
        test_env = await self._prepare_test_environment(execution, test_suite, environment)

        # Determine test command based on test case type
        command = await self._build_test_command(test_case, test_suite, test_env)

        # Execute the test
        try:
            result = await self._run_test_command(command, test_env, test_suite.timeout_seconds)

            # Parse test output and determine success
            success = result["returncode"] == 0

            result_data = {
                "command": command,
                "returncode": result["returncode"],
                "stdout": result["stdout"],
                "stderr": result["stderr"],
                "status": "passed" if success else "failed",
            }

            return success, result_data

        except asyncio.TimeoutError:
            logger.warning(f"Test case {test_case} timed out")
            return False, {
                "error": "Test execution timed out",
                "status": "timeout",
                "timeout_seconds": test_suite.timeout_seconds,
            }

        except Exception as e:
            logger.error(f"Test case {test_case} failed with error: {e}")
            return False, {
                "error": str(e),
                "status": "error",
            }

    async def _prepare_test_environment(
        self,
        execution: TestExecutionModel,
        test_suite: TestSuiteModel,
        environment: Optional[TestEnvironmentModel] = None,
    ) -> Dict[str, Any]:
        """Prepare the test execution environment."""
        test_env = {
            "working_directory": None,
            "environment_variables": {},
            "isolation": self._isolation_enabled,
        }

        # Base environment variables
        test_env["environment_variables"] = {
            "NOVA_FORGE_EXECUTION_ID": execution.execution_id,
            "NOVA_FORGE_TEST_SUITE": test_suite.name,
            "NOVA_FORGE_TEST_MODE": "orchestrated",
        }

        # Add suite configuration as environment variables
        for key, value in test_suite.configuration.items():
            env_key = f"NOVA_FORGE_CONFIG_{key.upper()}"
            test_env["environment_variables"][env_key] = str(value)

        # Add execution parameters as environment variables
        for key, value in execution.parameters.items():
            env_key = f"NOVA_FORGE_PARAM_{key.upper()}"
            test_env["environment_variables"][env_key] = str(value)

        # Environment-specific configuration
        if environment:
            test_env["environment_variables"]["NOVA_FORGE_ENVIRONMENT"] = environment.name
            test_env["environment_variables"]["NOVA_FORGE_ENV_TYPE"] = environment.environment_type

            # Add environment configuration
            for key, value in environment.configuration.items():
                env_key = f"NOVA_FORGE_ENV_{key.upper()}"
                test_env["environment_variables"][env_key] = str(value)

        # Create isolated working directory if needed
        if self._isolation_enabled:
            temp_dir = tempfile.mkdtemp(prefix=f"nova_forge_test_{execution.execution_id}_")
            test_env["working_directory"] = temp_dir
            logger.info(f"Created isolated test directory: {temp_dir}")

        return test_env

    async def _build_test_command(
        self,
        test_case: str,
        test_suite: TestSuiteModel,
        test_env: Dict[str, Any],
    ) -> List[str]:
        """Build the command to execute a test case."""
        # This is a simplified implementation
        # In a real system, you'd have more sophisticated test command building

        if test_case.endswith(".py"):
            # Python test
            return ["python", "-m", "pytest", test_case, "-v"]
        elif test_case.endswith(".js") or test_case.endswith(".ts"):
            # JavaScript/TypeScript test
            return ["npm", "test", test_case]
        elif test_case.endswith(".java"):
            # Java test
            return ["mvn", "test", f"-Dtest={test_case}"]
        else:
            # Generic test command
            return ["bash", "-c", test_case]

    async def _run_test_command(
        self,
        command: List[str],
        test_env: Dict[str, Any],
        timeout_seconds: int,
    ) -> Dict[str, Any]:
        """Run a test command and capture output."""
        env = test_env["environment_variables"].copy()
        cwd = test_env.get("working_directory")

        logger.info(f"Running command: {' '.join(command)}")
        logger.debug(f"Working directory: {cwd}")
        logger.debug(f"Environment variables: {list(env.keys())}")

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
                cwd=cwd,
            )

            # Wait for completion with timeout
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout_seconds + self._timeout_buffer,
            )

            return {
                "returncode": process.returncode,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
            }

        except asyncio.TimeoutError:
            # Kill the process if it's still running
            if process.returncode is None:
                process.kill()
                await process.wait()
            raise

    async def _record_test_result(
        self,
        execution_id: str,
        test_case: str,
        success: bool,
        duration: float,
        result_data: Dict[str, Any],
    ) -> None:
        """Record a test result in the database."""
        if not self.session_manager:
            return

        try:
            with self.session_manager.get_session() as session:
                # Determine status
                if result_data.get("status") == "timeout":
                    status = TestStatus.ERROR
                elif result_data.get("status") == "error":
                    status = TestStatus.ERROR
                elif success:
                    status = TestStatus.PASSED
                else:
                    status = TestStatus.FAILED

                # Extract error information
                error_message = result_data.get("error")
                stack_trace = result_data.get("stderr") if not success else None
                output = result_data.get("stdout", "")

                # Create test result record
                test_result = TestResultModel(
                    execution_id=execution_id,
                    test_case_name=Path(test_case).stem,
                    test_case_path=test_case,
                    status=status,
                    duration_seconds=duration,
                    error_message=error_message,
                    stack_trace=stack_trace,
                    output=output,
                    assertions=[],  # Would be populated by test framework parsers
                    metrics={"execution_time": duration},
                    artifacts=[],  # Would be populated with test artifacts
                    tags=[],
                    retry_attempt=0,
                )

                session.add(test_result)
                session.commit()

                logger.info(f"Recorded test result for {test_case}: {status}")

        except Exception as e:
            logger.error(f"Failed to record test result for {test_case}: {e}")

    async def _record_test_metrics(
        self,
        execution_id: str,
        metrics: Dict[str, Any],
    ) -> None:
        """Record test execution metrics."""
        if not self.session_manager:
            return

        try:
            with self.session_manager.get_session() as session:
                for metric_name, metric_value in metrics.items():
                    if isinstance(metric_value, (int, float)):
                        metric_record = TestMetricsModel(
                            execution_id=execution_id,
                            metric_name=metric_name,
                            metric_value=float(metric_value),
                            metric_unit="",  # Would be inferred or specified
                            metric_type="gauge",  # Would be determined based on metric
                            dimensions={},
                        )
                        session.add(metric_record)

                session.commit()
                logger.info(f"Recorded {len(metrics)} metrics for execution {execution_id}")

        except Exception as e:
            logger.error(f"Failed to record metrics for execution {execution_id}: {e}")

    async def cleanup_execution(self, execution_id: str) -> None:
        """Clean up resources after test execution."""
        # This would clean up any temporary directories, processes, etc.
        logger.info(f"Cleaning up execution {execution_id}")
        # Implementation would go here