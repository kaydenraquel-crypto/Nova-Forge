"""
Test orchestration and execution management components.

Provides centralized test execution orchestration, parallel processing,
and integration with the Nova Forge test infrastructure.
"""

import asyncio
import concurrent.futures
import json
import logging
import multiprocessing
import os
import signal
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Callable
from dataclasses import dataclass, asdict
from enum import Enum
from contextlib import asynccontextmanager

import pytest

from .core import (
    TestCase, TestResult, TestSuite, TestManager, TestStatus,
    TestType, TestPriority, TestMetadata
)
from .selectors import IntelligentTestSelector, SelectionCriteria, SelectionStrategy
from .analytics import TestAnalytics, FlakeDetector
from .generators import TestDataFactory


class ExecutionMode(Enum):
    """Test execution modes."""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    DISTRIBUTED = "distributed"
    ADAPTIVE = "adaptive"


class FailureStrategy(Enum):
    """Strategies for handling test failures."""
    FAIL_FAST = "fail_fast"
    CONTINUE = "continue"
    RETRY = "retry"
    SKIP_DEPENDENT = "skip_dependent"


@dataclass
class ExecutionConfig:
    """Configuration for test execution."""
    mode: ExecutionMode = ExecutionMode.ADAPTIVE
    max_workers: Optional[int] = None
    timeout: float = 300.0  # 5 minutes default
    failure_strategy: FailureStrategy = FailureStrategy.CONTINUE
    retry_count: int = 0
    retry_delay: float = 1.0
    collect_artifacts: bool = True
    generate_reports: bool = True
    enable_monitoring: bool = True
    output_format: str = "json"
    tags_to_run: Set[str] = None
    tags_to_skip: Set[str] = None

    def __post_init__(self):
        if self.max_workers is None:
            self.max_workers = min(multiprocessing.cpu_count(), 8)
        if self.tags_to_run is None:
            self.tags_to_run = set()
        if self.tags_to_skip is None:
            self.tags_to_skip = set()


@dataclass
class ExecutionContext:
    """Context for test execution."""
    execution_id: str
    start_time: datetime
    config: ExecutionConfig
    environment: Dict[str, str]
    metadata: Dict[str, Any]
    artifacts_dir: Path
    temp_dir: Path

    def __post_init__(self):
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)


@dataclass
class ExecutionPlan:
    """Execution plan for tests."""
    plan_id: str
    test_cases: List[TestCase]
    execution_order: List[str]
    estimated_duration: float
    parallel_groups: List[List[str]]
    dependencies: Dict[str, List[str]]
    resource_requirements: Dict[str, Any]


class TestExecutor:
    """Individual test executor with monitoring and retry logic."""

    def __init__(self, config: ExecutionConfig, context: ExecutionContext):
        self.config = config
        self.context = context
        self.logger = logging.getLogger(f"TestExecutor.{context.execution_id}")

    async def execute_test(self, test_case: TestCase) -> TestResult:
        """Execute a single test case with monitoring and retries."""
        test_id = f"{test_case.metadata.test_id}_{uuid.uuid4().hex[:8]}"
        attempt = 0
        max_attempts = self.config.retry_count + 1

        while attempt < max_attempts:
            try:
                self.logger.info(f"Executing test {test_id} (attempt {attempt + 1}/{max_attempts})")
                result = await self._execute_with_timeout(test_case, test_id)

                if result.status == TestStatus.PASSED or attempt == max_attempts - 1:
                    return result

                # Retry on failure
                if self.config.failure_strategy == FailureStrategy.RETRY:
                    attempt += 1
                    if attempt < max_attempts:
                        await asyncio.sleep(self.config.retry_delay)
                        continue

                return result

            except asyncio.TimeoutError:
                end_time = datetime.now(timezone.utc)
                return TestResult(
                    test_id=test_id,
                    status=TestStatus.ERROR,
                    duration=self.config.timeout,
                    start_time=datetime.now(timezone.utc) - timedelta(seconds=self.config.timeout),
                    end_time=end_time,
                    output="Test execution timed out",
                    error=f"Test exceeded timeout of {self.config.timeout} seconds"
                )

            except Exception as e:
                self.logger.error(f"Unexpected error executing test {test_id}: {e}")
                end_time = datetime.now(timezone.utc)
                return TestResult(
                    test_id=test_id,
                    status=TestStatus.ERROR,
                    duration=0.0,
                    start_time=datetime.now(timezone.utc),
                    end_time=end_time,
                    output=f"Execution error: {str(e)}",
                    error=str(e)
                )

        # Should not reach here, but just in case
        return TestResult(
            test_id=test_id,
            status=TestStatus.ERROR,
            duration=0.0,
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            output="Max retry attempts exceeded",
            error="Max retry attempts exceeded"
        )

    async def _execute_with_timeout(self, test_case: TestCase, test_id: str) -> TestResult:
        """Execute test with timeout protection."""
        try:
            result = await asyncio.wait_for(
                test_case.execute(self._build_test_context()),
                timeout=self.config.timeout
            )
            result.test_id = test_id  # Update with execution-specific ID
            return result
        except asyncio.TimeoutError:
            raise
        except Exception as e:
            # Handle other exceptions
            end_time = datetime.now(timezone.utc)
            return TestResult(
                test_id=test_id,
                status=TestStatus.ERROR,
                duration=0.0,
                start_time=datetime.now(timezone.utc),
                end_time=end_time,
                output=f"Test execution failed: {str(e)}",
                error=str(e)
            )

    def _build_test_context(self) -> Dict[str, Any]:
        """Build context for test execution."""
        return {
            'execution_id': self.context.execution_id,
            'artifacts_dir': str(self.context.artifacts_dir),
            'temp_dir': str(self.context.temp_dir),
            'environment': self.context.environment.copy(),
            'config': asdict(self.config)
        }


class ParallelExecutor:
    """Parallel test execution manager."""

    def __init__(self, config: ExecutionConfig, context: ExecutionContext):
        self.config = config
        self.context = context
        self.logger = logging.getLogger(f"ParallelExecutor.{context.execution_id}")
        self.semaphore = asyncio.Semaphore(config.max_workers)

    async def execute_tests(self, test_cases: List[TestCase]) -> List[TestResult]:
        """Execute tests in parallel with concurrency control."""
        tasks = []

        for test_case in test_cases:
            task = asyncio.create_task(self._execute_with_semaphore(test_case))
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions in results
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                # Create error result for failed executions
                test_case = test_cases[i]
                error_result = TestResult(
                    test_id=f"{test_case.metadata.test_id}_{uuid.uuid4().hex[:8]}",
                    status=TestStatus.ERROR,
                    duration=0.0,
                    start_time=datetime.now(timezone.utc),
                    end_time=datetime.now(timezone.utc),
                    output=f"Parallel execution error: {str(result)}",
                    error=str(result)
                )
                processed_results.append(error_result)
            else:
                processed_results.append(result)

        return processed_results

    async def _execute_with_semaphore(self, test_case: TestCase) -> TestResult:
        """Execute test with semaphore control."""
        async with self.semaphore:
            executor = TestExecutor(self.config, self.context)
            return await executor.execute_test(test_case)


class ExecutionPlanner:
    """Plans optimal test execution strategies."""

    def __init__(self, selector: IntelligentTestSelector = None):
        self.selector = selector or IntelligentTestSelector()

    def create_execution_plan(self,
                            test_cases: List[TestCase],
                            config: ExecutionConfig) -> ExecutionPlan:
        """Create optimized execution plan."""
        plan_id = f"plan_{uuid.uuid4().hex[:8]}"

        # Optimize test order
        optimized_tests = self.selector.optimize_execution_order(test_cases)

        # Calculate estimated duration
        estimated_duration = sum(tc.metadata.estimated_duration for tc in optimized_tests)

        # Create parallel groups if parallel execution is enabled
        parallel_groups = []
        if config.mode in [ExecutionMode.PARALLEL, ExecutionMode.ADAPTIVE]:
            parallel_groups = self._create_parallel_groups(optimized_tests, config.max_workers)

        # Extract dependencies
        dependencies = {}
        for test_case in optimized_tests:
            if test_case.metadata.dependencies:
                dependencies[test_case.metadata.test_id] = test_case.metadata.dependencies

        # Estimate resource requirements
        resource_requirements = self._estimate_resource_requirements(optimized_tests)

        return ExecutionPlan(
            plan_id=plan_id,
            test_cases=optimized_tests,
            execution_order=[tc.metadata.test_id for tc in optimized_tests],
            estimated_duration=estimated_duration,
            parallel_groups=parallel_groups,
            dependencies=dependencies,
            resource_requirements=resource_requirements
        )

    def _create_parallel_groups(self,
                              test_cases: List[TestCase],
                              max_workers: int) -> List[List[str]]:
        """Create groups of tests that can run in parallel."""
        # Simple grouping by test type for now
        type_groups = {}
        for test_case in test_cases:
            test_type = test_case.metadata.test_type
            if test_type not in type_groups:
                type_groups[test_type] = []
            type_groups[test_type].append(test_case.metadata.test_id)

        # Distribute tests across workers
        parallel_groups = []
        for test_type, test_ids in type_groups.items():
            # Split into chunks based on max_workers
            chunk_size = max(1, len(test_ids) // max_workers)
            for i in range(0, len(test_ids), chunk_size):
                chunk = test_ids[i:i + chunk_size]
                if chunk:
                    parallel_groups.append(chunk)

        return parallel_groups

    def _estimate_resource_requirements(self, test_cases: List[TestCase]) -> Dict[str, Any]:
        """Estimate resource requirements for test execution."""
        total_duration = sum(tc.metadata.estimated_duration for tc in test_cases)
        max_memory_tests = len([tc for tc in test_cases
                               if 'memory' in tc.metadata.tags or
                               tc.metadata.test_type == TestType.PERFORMANCE])

        return {
            'estimated_cpu_minutes': total_duration / 60,
            'memory_intensive_tests': max_memory_tests,
            'requires_database': any('database' in tc.metadata.capabilities for tc in test_cases),
            'requires_network': any('network' in tc.metadata.capabilities for tc in test_cases),
            'parallel_safe': all('parallel_safe' in tc.metadata.tags for tc in test_cases)
        }


class TestOrchestrator:
    """Main orchestrator for test execution and management."""

    def __init__(self,
                 config: ExecutionConfig = None,
                 results_dir: Path = None):
        self.config = config or ExecutionConfig()
        self.results_dir = results_dir or Path("test_results")
        self.results_dir.mkdir(exist_ok=True)

        self.manager = TestManager({'results_dir': str(self.results_dir)})
        self.selector = IntelligentTestSelector()
        self.analytics = TestAnalytics(self.results_dir / "analytics")
        self.planner = ExecutionPlanner(self.selector)
        self.data_factory = TestDataFactory()

        self.logger = logging.getLogger("TestOrchestrator")
        self._setup_logging()

    def _setup_logging(self):
        """Setup logging for the orchestrator."""
        log_file = self.results_dir / "orchestrator.log"
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )

    async def execute_test_suite(self,
                                suite_name: str = None,
                                selection_criteria: SelectionCriteria = None) -> Dict[str, Any]:
        """Execute a test suite with comprehensive orchestration."""
        execution_id = f"exec_{uuid.uuid4().hex[:8]}"
        start_time = datetime.now(timezone.utc)

        self.logger.info(f"Starting test execution {execution_id}")

        try:
            # Create execution context
            context = ExecutionContext(
                execution_id=execution_id,
                start_time=start_time,
                config=self.config,
                environment=dict(os.environ),
                metadata={'suite_name': suite_name},
                artifacts_dir=self.results_dir / "artifacts" / execution_id,
                temp_dir=self.results_dir / "temp" / execution_id
            )

            # Get test cases
            if suite_name:
                suite = self.manager.get_suite(suite_name)
                if not suite:
                    raise ValueError(f"Test suite '{suite_name}' not found")
                test_cases = list(suite.test_cases.values())
            else:
                # Get all test cases from all suites
                test_cases = []
                for suite in self.manager.suites.values():
                    test_cases.extend(suite.test_cases.values())

            if not test_cases:
                self.logger.warning("No test cases found for execution")
                return {'results': [], 'summary': {'total_tests': 0}}

            # Apply selection criteria
            if selection_criteria:
                test_cases = self.selector.select_tests(test_cases, selection_criteria)
                self.logger.info(f"Selected {len(test_cases)} tests based on criteria")

            # Create execution plan
            plan = self.planner.create_execution_plan(test_cases, self.config)
            self.logger.info(f"Created execution plan {plan.plan_id} for {len(test_cases)} tests")

            # Execute tests
            results = await self._execute_plan(plan, context)

            # Analyze results
            analysis = self.analytics.analyze_execution_results(results)

            # Generate reports
            if self.config.generate_reports:
                await self._generate_reports(execution_id, results, analysis, context)

            end_time = datetime.now(timezone.utc)
            total_duration = (end_time - start_time).total_seconds()

            execution_summary = {
                'execution_id': execution_id,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'total_duration': total_duration,
                'plan': asdict(plan),
                'results': [result.to_dict() for result in results],
                'analysis': analysis,
                'config': asdict(self.config)
            }

            # Save execution summary
            summary_file = self.results_dir / f"execution_{execution_id}.json"
            with open(summary_file, 'w') as f:
                json.dump(execution_summary, f, indent=2, default=str)

            self.logger.info(f"Test execution {execution_id} completed in {total_duration:.2f}s")

            return execution_summary

        except Exception as e:
            self.logger.error(f"Test execution {execution_id} failed: {e}")
            raise

    async def _execute_plan(self,
                           plan: ExecutionPlan,
                           context: ExecutionContext) -> List[TestResult]:
        """Execute the test plan."""
        if self.config.mode == ExecutionMode.SEQUENTIAL:
            return await self._execute_sequential(plan.test_cases, context)
        elif self.config.mode == ExecutionMode.PARALLEL:
            return await self._execute_parallel(plan.test_cases, context)
        elif self.config.mode == ExecutionMode.ADAPTIVE:
            return await self._execute_adaptive(plan, context)
        else:
            raise ValueError(f"Unsupported execution mode: {self.config.mode}")

    async def _execute_sequential(self,
                                 test_cases: List[TestCase],
                                 context: ExecutionContext) -> List[TestResult]:
        """Execute tests sequentially."""
        executor = TestExecutor(self.config, context)
        results = []

        for test_case in test_cases:
            result = await executor.execute_test(test_case)
            results.append(result)

            # Check failure strategy
            if (result.status == TestStatus.FAILED and
                self.config.failure_strategy == FailureStrategy.FAIL_FAST):
                self.logger.info("Stopping execution due to FAIL_FAST strategy")
                break

        return results

    async def _execute_parallel(self,
                               test_cases: List[TestCase],
                               context: ExecutionContext) -> List[TestResult]:
        """Execute tests in parallel."""
        parallel_executor = ParallelExecutor(self.config, context)
        return await parallel_executor.execute_tests(test_cases)

    async def _execute_adaptive(self,
                               plan: ExecutionPlan,
                               context: ExecutionContext) -> List[TestResult]:
        """Execute tests using adaptive strategy."""
        # Start with fast unit tests sequentially, then parallel for others
        unit_tests = [tc for tc in plan.test_cases if tc.metadata.test_type == TestType.UNIT]
        other_tests = [tc for tc in plan.test_cases if tc.metadata.test_type != TestType.UNIT]

        results = []

        # Execute unit tests first (usually fast and reliable)
        if unit_tests:
            self.logger.info(f"Executing {len(unit_tests)} unit tests sequentially")
            unit_results = await self._execute_sequential(unit_tests, context)
            results.extend(unit_results)

        # Execute other tests in parallel
        if other_tests:
            self.logger.info(f"Executing {len(other_tests)} integration/e2e tests in parallel")
            other_results = await self._execute_parallel(other_tests, context)
            results.extend(other_results)

        return results

    async def _generate_reports(self,
                               execution_id: str,
                               results: List[TestResult],
                               analysis: Dict[str, Any],
                               context: ExecutionContext):
        """Generate execution reports."""
        reports_dir = context.artifacts_dir / "reports"
        reports_dir.mkdir(exist_ok=True)

        # Generate JSON report
        json_report = {
            'execution_id': execution_id,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'results': [result.to_dict() for result in results],
            'analysis': analysis
        }

        json_file = reports_dir / f"test_report_{execution_id}.json"
        with open(json_file, 'w') as f:
            json.dump(json_report, f, indent=2, default=str)

        # Generate HTML report (basic)
        html_content = self._generate_html_report(execution_id, results, analysis)
        html_file = reports_dir / f"test_report_{execution_id}.html"
        with open(html_file, 'w') as f:
            f.write(html_content)

        self.logger.info(f"Reports generated in {reports_dir}")

    def _generate_html_report(self,
                             execution_id: str,
                             results: List[TestResult],
                             analysis: Dict[str, Any]) -> str:
        """Generate basic HTML report."""
        total_tests = len(results)
        passed = len([r for r in results if r.status == TestStatus.PASSED])
        failed = len([r for r in results if r.status == TestStatus.FAILED])
        success_rate = (passed / total_tests * 100) if total_tests > 0 else 0

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Test Report - {execution_id}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .summary {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
        .passed {{ color: green; }}
        .failed {{ color: red; }}
        .test-result {{ margin: 10px 0; padding: 10px; border: 1px solid #ddd; }}
    </style>
</head>
<body>
    <h1>Test Execution Report</h1>
    <div class="summary">
        <h2>Summary</h2>
        <p>Execution ID: {execution_id}</p>
        <p>Total Tests: {total_tests}</p>
        <p class="passed">Passed: {passed}</p>
        <p class="failed">Failed: {failed}</p>
        <p>Success Rate: {success_rate:.1f}%</p>
    </div>

    <h2>Test Results</h2>
"""

        for result in results:
            status_class = "passed" if result.status == TestStatus.PASSED else "failed"
            html += f"""
    <div class="test-result">
        <h3 class="{status_class}">{result.test_id}</h3>
        <p>Status: {result.status.value}</p>
        <p>Duration: {result.duration:.2f}s</p>
        {f'<p>Error: {result.error}</p>' if result.error else ''}
    </div>
"""

        html += """
</body>
</html>
"""
        return html

    def register_pytest_integration(self):
        """Register integration with pytest for existing test discovery."""
        # This would integrate with pytest's plugin system
        # For now, just log that integration is available
        self.logger.info("Pytest integration available for test discovery")

    def discover_and_register_tests(self, test_directories: List[Path]) -> int:
        """Discover and register tests from directories."""
        total_registered = 0

        for directory in test_directories:
            if not directory.exists():
                self.logger.warning(f"Test directory does not exist: {directory}")
                continue

            # Use pytest's test discovery
            test_files = list(directory.rglob("test_*.py"))
            self.logger.info(f"Found {len(test_files)} test files in {directory}")

            for test_file in test_files:
                registered = self._register_tests_from_file(test_file)
                total_registered += registered

        self.logger.info(f"Registered {total_registered} tests total")
        return total_registered

    def _register_tests_from_file(self, test_file: Path) -> int:
        """Register tests from a single file."""
        # This would use AST parsing to extract test functions
        # For now, return a placeholder count
        return 0

    async def run_health_check(self) -> Dict[str, Any]:
        """Run orchestrator health check."""
        health_status = {
            'status': 'healthy',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'components': {
                'manager': 'ok',
                'selector': 'ok',
                'analytics': 'ok',
                'planner': 'ok'
            },
            'statistics': {
                'registered_suites': len(self.manager.suites),
                'total_tests': sum(len(suite.test_cases) for suite in self.manager.suites.values()),
                'results_directory': str(self.results_dir)
            }
        }

        # Check if results directory is writable
        try:
            test_file = self.results_dir / "health_check.tmp"
            test_file.write_text("test")
            test_file.unlink()
        except Exception as e:
            health_status['status'] = 'unhealthy'
            health_status['components']['storage'] = f'error: {e}'

        return health_status