"""
Advanced Test Orchestrator for Nova Forge Phase 3.

This module provides the central orchestration engine for all testing activities,
including AI-driven test generation, intelligent test selection, execution optimization,
and comprehensive reporting across all test types and frameworks.
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import threading
from queue import Queue, PriorityQueue

import pytest
import coverage
from pydantic import BaseModel

from ..core import TestStatus, TestType, TestPriority
from ..analytics import FlakynessDetector, TestAnalytics
from ..selectors import IntelligentTestSelector
from ..generators import AITestGenerator


class OrchestratorMode(Enum):
    """Test orchestration execution modes."""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    ADAPTIVE = "adaptive"
    AI_OPTIMIZED = "ai_optimized"


class ExecutionStrategy(Enum):
    """Test execution strategies."""
    FASTEST_FIRST = "fastest_first"
    PRIORITY_FIRST = "priority_first"
    RISK_BASED = "risk_based"
    DEPENDENCY_AWARE = "dependency_aware"
    COVERAGE_OPTIMIZED = "coverage_optimized"


@dataclass
class OrchestratorConfig:
    """Configuration for test orchestrator."""
    mode: OrchestratorMode = OrchestratorMode.ADAPTIVE
    strategy: ExecutionStrategy = ExecutionStrategy.RISK_BASED
    max_parallel_workers: int = 4
    timeout_seconds: int = 3600
    retry_failed_tests: bool = True
    max_retries: int = 2
    enable_ai_generation: bool = True
    enable_flakiness_detection: bool = True
    enable_coverage_tracking: bool = True
    enable_real_time_reporting: bool = True
    test_data_isolation: bool = True
    environment_cleanup: bool = True


@dataclass
class TestExecution:
    """Represents a single test execution."""
    test_id: str
    test_name: str
    test_type: TestType
    priority: TestPriority
    tags: Set[str]
    dependencies: List[str]
    estimated_duration: float
    status: TestStatus = TestStatus.PENDING
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error_message: Optional[str] = None
    coverage_data: Optional[Dict[str, Any]] = None
    metrics: Dict[str, Any] = None
    retry_count: int = 0

    @property
    def duration(self) -> Optional[float]:
        """Calculate execution duration."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration': self.duration,
            'tags': list(self.tags)
        }


@dataclass
class OrchestrationResult:
    """Results of test orchestration execution."""
    session_id: str
    start_time: datetime
    end_time: datetime
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    error_tests: int
    total_duration: float
    coverage_percentage: Optional[float]
    flakiness_score: float
    executions: List[TestExecution]
    ai_generated_tests: int = 0
    optimization_score: float = 0.0

    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.total_tests == 0:
            return 1.0
        return self.passed_tests / self.total_tests

    @property
    def efficiency_score(self) -> float:
        """Calculate execution efficiency score."""
        if not self.executions:
            return 0.0

        # Factor in duration vs estimated, parallelization, and success rate
        actual_duration = self.total_duration
        estimated_duration = sum(e.estimated_duration for e in self.executions)

        duration_efficiency = min(1.0, estimated_duration / actual_duration) if actual_duration > 0 else 0.0
        success_efficiency = self.success_rate

        return (duration_efficiency + success_efficiency) / 2

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'success_rate': self.success_rate,
            'efficiency_score': self.efficiency_score,
            'executions': [e.to_dict() for e in self.executions]
        }


class TestOrchestrator:
    """
    Advanced test orchestrator that manages all aspects of test execution.

    Provides intelligent test selection, parallel execution, AI-driven optimization,
    real-time monitoring, and comprehensive reporting capabilities.
    """

    def __init__(self, config: OrchestratorConfig, work_dir: Path = Path("test_orchestrator")):
        """
        Initialize the test orchestrator.

        Args:
            config: Orchestrator configuration
            work_dir: Working directory for orchestrator artifacts
        """
        self.config = config
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True)

        # Initialize components
        self.test_selector = IntelligentTestSelector()
        self.ai_generator = AITestGenerator() if config.enable_ai_generation else None
        self.flakiness_detector = FlakynessDetector() if config.enable_flakiness_detection else None
        self.analytics = TestAnalytics()

        # Execution state
        self.current_session_id: Optional[str] = None
        self.execution_queue = PriorityQueue()
        self.running_tests: Dict[str, TestExecution] = {}
        self.completed_tests: List[TestExecution] = {}
        self.failed_tests: List[TestExecution] = {}

        # Threading and concurrency
        self.thread_pool = ThreadPoolExecutor(max_workers=config.max_parallel_workers)
        self.process_pool = ProcessPoolExecutor(max_workers=max(2, config.max_parallel_workers // 2))
        self.execution_lock = threading.Lock()

        # Coverage tracking
        self.coverage_data = coverage.Coverage() if config.enable_coverage_tracking else None

        # Monitoring and callbacks
        self.status_callbacks: List[Callable[[TestExecution], None]] = []
        self.progress_callbacks: List[Callable[[Dict[str, Any]], None]] = []

        # Setup logging
        self._setup_logging()

    def _setup_logging(self):
        """Setup orchestrator logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"orchestrator.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "orchestrator.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def add_status_callback(self, callback: Callable[[TestExecution], None]):
        """Add callback for test status changes."""
        self.status_callbacks.append(callback)

    def add_progress_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """Add callback for progress updates."""
        self.progress_callbacks.append(callback)

    def _notify_status_change(self, execution: TestExecution):
        """Notify status change callbacks."""
        for callback in self.status_callbacks:
            try:
                callback(execution)
            except Exception as e:
                self.logger.error(f"Status callback error: {str(e)}")

    def _notify_progress(self, progress_data: Dict[str, Any]):
        """Notify progress callbacks."""
        for callback in self.progress_callbacks:
            try:
                callback(progress_data)
            except Exception as e:
                self.logger.error(f"Progress callback error: {str(e)}")

    async def discover_tests(self, test_paths: List[str],
                           filters: Optional[Dict[str, Any]] = None) -> List[TestExecution]:
        """
        Discover tests from specified paths and apply filters.

        Args:
            test_paths: List of paths to discover tests from
            filters: Optional filters to apply during discovery

        Returns:
            List of discovered test executions
        """
        self.logger.info(f"Discovering tests from paths: {test_paths}")

        discovered_tests = []

        for test_path in test_paths:
            path = Path(test_path)

            if path.is_file() and path.suffix == '.py':
                # Single test file
                tests = await self._discover_tests_in_file(path)
                discovered_tests.extend(tests)
            elif path.is_dir():
                # Directory of tests
                for test_file in path.rglob("test_*.py"):
                    tests = await self._discover_tests_in_file(test_file)
                    discovered_tests.extend(tests)
            else:
                self.logger.warning(f"Invalid test path: {test_path}")

        # Apply filters
        if filters:
            discovered_tests = self._apply_filters(discovered_tests, filters)

        self.logger.info(f"Discovered {len(discovered_tests)} tests")

        return discovered_tests

    async def _discover_tests_in_file(self, test_file: Path) -> List[TestExecution]:
        """Discover tests in a single file."""
        tests = []

        try:
            # Use pytest collection to discover tests
            collected_items = pytest.collect_tests(str(test_file))

            for item in collected_items:
                test_execution = TestExecution(
                    test_id=str(uuid.uuid4()),
                    test_name=item.name,
                    test_type=self._infer_test_type(item),
                    priority=self._infer_test_priority(item),
                    tags=self._extract_test_tags(item),
                    dependencies=self._extract_dependencies(item),
                    estimated_duration=self._estimate_duration(item)
                )
                tests.append(test_execution)

        except Exception as e:
            self.logger.error(f"Failed to discover tests in {test_file}: {str(e)}")

        return tests

    def _apply_filters(self, tests: List[TestExecution],
                      filters: Dict[str, Any]) -> List[TestExecution]:
        """Apply filters to test list."""
        filtered_tests = tests

        # Filter by test type
        if 'test_types' in filters:
            test_types = set(filters['test_types'])
            filtered_tests = [t for t in filtered_tests if t.test_type in test_types]

        # Filter by priority
        if 'max_priority' in filters:
            max_priority = TestPriority(filters['max_priority'])
            filtered_tests = [t for t in filtered_tests if t.priority.value <= max_priority.value]

        # Filter by tags
        if 'required_tags' in filters:
            required_tags = set(filters['required_tags'])
            filtered_tests = [t for t in filtered_tests if required_tags.issubset(t.tags)]

        # Filter by excluded tags
        if 'excluded_tags' in filters:
            excluded_tags = set(filters['excluded_tags'])
            filtered_tests = [t for t in filtered_tests if not excluded_tags.intersection(t.tags)]

        return filtered_tests

    def _infer_test_type(self, pytest_item) -> TestType:
        """Infer test type from pytest item."""
        # Extract from test markers or filename patterns
        if hasattr(pytest_item, 'keywords'):
            if 'integration' in pytest_item.keywords:
                return TestType.INTEGRATION
            elif 'e2e' in pytest_item.keywords:
                return TestType.E2E
            elif 'performance' in pytest_item.keywords:
                return TestType.PERFORMANCE
            elif 'api' in pytest_item.keywords:
                return TestType.API

        # Default to unit test
        return TestType.UNIT

    def _infer_test_priority(self, pytest_item) -> TestPriority:
        """Infer test priority from pytest item."""
        # Extract from test markers
        if hasattr(pytest_item, 'keywords'):
            if 'critical' in pytest_item.keywords:
                return TestPriority.CRITICAL
            elif 'high' in pytest_item.keywords:
                return TestPriority.HIGH
            elif 'low' in pytest_item.keywords:
                return TestPriority.LOW

        # Default to medium priority
        return TestPriority.MEDIUM

    def _extract_test_tags(self, pytest_item) -> Set[str]:
        """Extract tags from pytest item."""
        tags = set()

        # Extract from pytest markers
        if hasattr(pytest_item, 'keywords'):
            for keyword in pytest_item.keywords:
                if not keyword.startswith('_'):  # Skip private keywords
                    tags.add(keyword)

        return tags

    def _extract_dependencies(self, pytest_item) -> List[str]:
        """Extract test dependencies from pytest item."""
        dependencies = []

        # Look for dependency markers
        if hasattr(pytest_item, 'iter_markers'):
            for marker in pytest_item.iter_markers('depends'):
                dependencies.extend(marker.args)

        return dependencies

    def _estimate_duration(self, pytest_item) -> float:
        """Estimate test duration based on historical data or heuristics."""
        # Use historical data if available
        test_name = pytest_item.name
        historical_duration = self.analytics.get_average_duration(test_name)

        if historical_duration:
            return historical_duration

        # Use heuristics based on test type and complexity
        test_type = self._infer_test_type(pytest_item)

        duration_estimates = {
            TestType.UNIT: 1.0,
            TestType.INTEGRATION: 5.0,
            TestType.E2E: 30.0,
            TestType.PERFORMANCE: 60.0,
            TestType.API: 3.0,
            TestType.UI: 15.0
        }

        return duration_estimates.get(test_type, 5.0)

    async def generate_ai_tests(self, source_paths: List[str],
                              target_coverage: float = 0.9) -> List[TestExecution]:
        """
        Generate AI-driven tests for improved coverage.

        Args:
            source_paths: Source code paths to analyze
            target_coverage: Target coverage percentage

        Returns:
            List of generated test executions
        """
        if not self.ai_generator:
            self.logger.warning("AI test generation disabled")
            return []

        self.logger.info(f"Generating AI tests for paths: {source_paths}")

        generated_tests = []

        for source_path in source_paths:
            path = Path(source_path)

            if path.is_file() and path.suffix == '.py':
                # Analyze single file
                tests = await self.ai_generator.generate_tests_for_file(path, target_coverage)
                generated_tests.extend(tests)
            elif path.is_dir():
                # Analyze directory
                tests = await self.ai_generator.generate_tests_for_directory(path, target_coverage)
                generated_tests.extend(tests)

        # Convert to TestExecution objects
        test_executions = []
        for test_spec in generated_tests:
            execution = TestExecution(
                test_id=str(uuid.uuid4()),
                test_name=test_spec['name'],
                test_type=TestType(test_spec.get('type', 'unit')),
                priority=TestPriority(test_spec.get('priority', 'medium')),
                tags=set(test_spec.get('tags', [])),
                dependencies=test_spec.get('dependencies', []),
                estimated_duration=test_spec.get('estimated_duration', 2.0)
            )
            test_executions.append(execution)

        self.logger.info(f"Generated {len(test_executions)} AI tests")

        return test_executions

    async def select_optimal_tests(self, available_tests: List[TestExecution],
                                 context: Dict[str, Any]) -> List[TestExecution]:
        """
        Select optimal subset of tests based on strategy and context.

        Args:
            available_tests: Available tests to select from
            context: Execution context (changed files, time constraints, etc.)

        Returns:
            Selected tests for execution
        """
        self.logger.info(f"Selecting optimal tests from {len(available_tests)} available")

        if self.config.strategy == ExecutionStrategy.FASTEST_FIRST:
            selected = sorted(available_tests, key=lambda t: t.estimated_duration)
        elif self.config.strategy == ExecutionStrategy.PRIORITY_FIRST:
            selected = sorted(available_tests, key=lambda t: t.priority.value)
        elif self.config.strategy == ExecutionStrategy.RISK_BASED:
            selected = await self.test_selector.select_by_risk(available_tests, context)
        elif self.config.strategy == ExecutionStrategy.DEPENDENCY_AWARE:
            selected = await self.test_selector.select_by_dependencies(available_tests)
        elif self.config.strategy == ExecutionStrategy.COVERAGE_OPTIMIZED:
            selected = await self.test_selector.select_by_coverage(available_tests, context)
        else:
            selected = available_tests

        # Apply time constraints if specified
        if 'max_execution_time' in context:
            selected = self._apply_time_constraints(selected, context['max_execution_time'])

        self.logger.info(f"Selected {len(selected)} tests for execution")

        return selected

    def _apply_time_constraints(self, tests: List[TestExecution],
                              max_time: float) -> List[TestExecution]:
        """Apply time constraints to test selection."""
        selected_tests = []
        total_time = 0.0

        # Sort by priority and estimated duration
        sorted_tests = sorted(tests, key=lambda t: (t.priority.value, t.estimated_duration))

        for test in sorted_tests:
            if total_time + test.estimated_duration <= max_time:
                selected_tests.append(test)
                total_time += test.estimated_duration
            else:
                break

        return selected_tests

    async def execute_tests(self, tests: List[TestExecution]) -> OrchestrationResult:
        """
        Execute selected tests using the configured orchestration mode.

        Args:
            tests: Tests to execute

        Returns:
            Orchestration execution results
        """
        session_id = str(uuid.uuid4())
        self.current_session_id = session_id
        start_time = datetime.now(timezone.utc)

        self.logger.info(f"Starting test execution session {session_id} with {len(tests)} tests")

        # Reset execution state
        self.execution_queue = PriorityQueue()
        self.running_tests.clear()
        self.completed_tests.clear()
        self.failed_tests.clear()

        # Start coverage tracking
        if self.coverage_data:
            self.coverage_data.start()

        try:
            # Queue tests for execution
            await self._queue_tests(tests)

            # Execute based on orchestration mode
            if self.config.mode == OrchestratorMode.SEQUENTIAL:
                await self._execute_sequential()
            elif self.config.mode == OrchestratorMode.PARALLEL:
                await self._execute_parallel()
            elif self.config.mode == OrchestratorMode.ADAPTIVE:
                await self._execute_adaptive()
            elif self.config.mode == OrchestratorMode.AI_OPTIMIZED:
                await self._execute_ai_optimized()

            # Stop coverage tracking
            if self.coverage_data:
                self.coverage_data.stop()
                coverage_percentage = self.coverage_data.report()
            else:
                coverage_percentage = None

            # Calculate results
            end_time = datetime.now(timezone.utc)
            total_duration = (end_time - start_time).total_seconds()

            all_executions = self.completed_tests + self.failed_tests

            # Calculate flakiness score
            flakiness_score = 0.0
            if self.flakiness_detector:
                flakiness_score = await self.flakiness_detector.calculate_session_flakiness(all_executions)

            result = OrchestrationResult(
                session_id=session_id,
                start_time=start_time,
                end_time=end_time,
                total_tests=len(tests),
                passed_tests=len([e for e in all_executions if e.status == TestStatus.PASSED]),
                failed_tests=len([e for e in all_executions if e.status == TestStatus.FAILED]),
                skipped_tests=len([e for e in all_executions if e.status == TestStatus.SKIPPED]),
                error_tests=len([e for e in all_executions if e.status == TestStatus.ERROR]),
                total_duration=total_duration,
                coverage_percentage=coverage_percentage,
                flakiness_score=flakiness_score,
                executions=all_executions
            )

            # Save execution results
            await self._save_execution_results(result)

            self.logger.info(f"Test execution completed: {result.success_rate:.1%} success rate")

            return result

        except Exception as e:
            self.logger.error(f"Test execution failed: {str(e)}")
            raise
        finally:
            self.current_session_id = None

    async def _queue_tests(self, tests: List[TestExecution]):
        """Queue tests for execution with priority ordering."""
        for test in tests:
            # Priority queue uses tuples: (priority, item)
            # Lower priority values have higher priority
            priority = (test.priority.value, time.time())  # Add timestamp for stable sorting
            self.execution_queue.put((priority, test))

    async def _execute_sequential(self):
        """Execute tests sequentially."""
        self.logger.info("Executing tests sequentially")

        while not self.execution_queue.empty():
            _, test = self.execution_queue.get()
            await self._execute_single_test(test)

    async def _execute_parallel(self):
        """Execute tests in parallel with fixed worker count."""
        self.logger.info(f"Executing tests in parallel with {self.config.max_parallel_workers} workers")

        async def worker():
            while not self.execution_queue.empty():
                try:
                    _, test = self.execution_queue.get_nowait()
                    await self._execute_single_test(test)
                except:
                    break  # Queue is empty

        # Create worker tasks
        workers = [asyncio.create_task(worker()) for _ in range(self.config.max_parallel_workers)]

        # Wait for all workers to complete
        await asyncio.gather(*workers)

    async def _execute_adaptive(self):
        """Execute tests with adaptive parallelization based on system resources."""
        self.logger.info("Executing tests with adaptive parallelization")

        import psutil

        # Monitor system resources and adjust workers dynamically
        initial_workers = min(self.config.max_parallel_workers, psutil.cpu_count())
        current_workers = initial_workers

        async def adaptive_worker():
            while not self.execution_queue.empty():
                try:
                    _, test = self.execution_queue.get_nowait()
                    await self._execute_single_test(test)
                except:
                    break

        # Start initial workers
        workers = [asyncio.create_task(adaptive_worker()) for _ in range(current_workers)]

        # Monitor and adjust workers
        while any(not w.done() for w in workers):
            await asyncio.sleep(5)  # Check every 5 seconds

            # Check system resources
            cpu_usage = psutil.cpu_percent(interval=1)
            memory_usage = psutil.virtual_memory().percent

            # Adjust worker count based on resources
            if cpu_usage < 70 and memory_usage < 80 and current_workers < self.config.max_parallel_workers:
                # Add worker
                new_worker = asyncio.create_task(adaptive_worker())
                workers.append(new_worker)
                current_workers += 1
                self.logger.info(f"Added worker, now using {current_workers} workers")
            elif (cpu_usage > 90 or memory_usage > 90) and current_workers > 1:
                # Remove worker (just don't replace completed ones)
                current_workers -= 1
                self.logger.info(f"Reduced workers to {current_workers}")

        # Wait for remaining workers
        await asyncio.gather(*workers, return_exceptions=True)

    async def _execute_ai_optimized(self):
        """Execute tests with AI-driven optimization."""
        self.logger.info("Executing tests with AI optimization")

        # Use AI to predict optimal execution order and parallelization
        if self.ai_generator:
            execution_plan = await self.ai_generator.optimize_execution_plan(
                list(self.execution_queue.queue)
            )

            # Execute according to AI plan
            for batch in execution_plan:
                batch_tasks = [self._execute_single_test(test) for _, test in batch]
                await asyncio.gather(*batch_tasks)
        else:
            # Fallback to adaptive execution
            await self._execute_adaptive()

    async def _execute_single_test(self, test: TestExecution):
        """Execute a single test."""
        test.start_time = datetime.now(timezone.utc)
        test.status = TestStatus.RUNNING

        with self.execution_lock:
            self.running_tests[test.test_id] = test

        self._notify_status_change(test)

        try:
            self.logger.info(f"Executing test: {test.test_name}")

            # Execute the test using pytest
            result = await self._run_pytest_test(test)

            # Update test status based on result
            if result['passed']:
                test.status = TestStatus.PASSED
            elif result['failed']:
                test.status = TestStatus.FAILED
                test.error_message = result.get('error_message')
            elif result['skipped']:
                test.status = TestStatus.SKIPPED
            else:
                test.status = TestStatus.ERROR
                test.error_message = result.get('error_message')

            # Store additional metrics
            test.metrics = result.get('metrics', {})
            test.coverage_data = result.get('coverage_data')

        except Exception as e:
            test.status = TestStatus.ERROR
            test.error_message = str(e)
            self.logger.error(f"Test execution error for {test.test_name}: {str(e)}")

        finally:
            test.end_time = datetime.now(timezone.utc)

            with self.execution_lock:
                self.running_tests.pop(test.test_id, None)

                if test.status == TestStatus.PASSED:
                    self.completed_tests.append(test)
                else:
                    self.failed_tests.append(test)

            self._notify_status_change(test)

            # Handle retries for failed tests
            if (test.status in [TestStatus.FAILED, TestStatus.ERROR] and
                self.config.retry_failed_tests and
                test.retry_count < self.config.max_retries):

                test.retry_count += 1
                test.status = TestStatus.PENDING

                # Re-queue for retry
                priority = (test.priority.value + 10, time.time())  # Lower priority for retries
                self.execution_queue.put((priority, test))

                self.logger.info(f"Retrying test {test.test_name} (attempt {test.retry_count + 1})")

    async def _run_pytest_test(self, test: TestExecution) -> Dict[str, Any]:
        """Run a single test using pytest."""
        # This is a simplified implementation
        # In practice, you would use pytest's programmatic API or subprocess

        try:
            # Simulate test execution
            await asyncio.sleep(min(test.estimated_duration, 10))  # Cap simulation time

            # Simulate random success/failure for demo
            import random
            success_rate = 0.85  # 85% success rate
            passed = random.random() < success_rate

            result = {
                'passed': passed,
                'failed': not passed,
                'skipped': False,
                'error_message': None if passed else "Simulated test failure",
                'metrics': {
                    'execution_time': test.estimated_duration,
                    'memory_usage': random.randint(10, 100)  # MB
                }
            }

            return result

        except Exception as e:
            return {
                'passed': False,
                'failed': False,
                'skipped': False,
                'error_message': str(e)
            }

    async def _save_execution_results(self, result: OrchestrationResult):
        """Save execution results to storage."""
        results_dir = self.work_dir / "results"
        results_dir.mkdir(exist_ok=True)

        # Save detailed results
        result_file = results_dir / f"execution_{result.session_id}.json"
        with open(result_file, 'w') as f:
            json.dump(result.to_dict(), f, indent=2, default=str)

        # Update analytics
        await self.analytics.record_execution_session(result)

        self.logger.info(f"Execution results saved to {result_file}")

    def get_execution_status(self) -> Dict[str, Any]:
        """Get current execution status."""
        with self.execution_lock:
            return {
                'session_id': self.current_session_id,
                'running_tests': len(self.running_tests),
                'completed_tests': len(self.completed_tests),
                'failed_tests': len(self.failed_tests),
                'queued_tests': self.execution_queue.qsize(),
                'current_tests': [
                    {
                        'test_id': test.test_id,
                        'test_name': test.test_name,
                        'status': test.status.value,
                        'duration': test.duration
                    }
                    for test in self.running_tests.values()
                ]
            }

    async def stop_execution(self):
        """Stop current test execution."""
        if self.current_session_id:
            self.logger.info(f"Stopping execution session {self.current_session_id}")

            # Clear execution queue
            while not self.execution_queue.empty():
                self.execution_queue.get()

            # Cancel running tests (in a real implementation)
            # For now, just mark them as stopped
            with self.execution_lock:
                for test in self.running_tests.values():
                    test.status = TestStatus.ERROR
                    test.error_message = "Execution stopped by user"
                    test.end_time = datetime.now(timezone.utc)

    async def cleanup(self):
        """Cleanup orchestrator resources."""
        self.logger.info("Cleaning up test orchestrator")

        # Stop any running execution
        await self.stop_execution()

        # Shutdown thread pools
        self.thread_pool.shutdown(wait=True)
        self.process_pool.shutdown(wait=True)

        # Save final analytics
        if self.analytics:
            await self.analytics.save_analytics_data(self.work_dir / "analytics.json")


# Factory function
def create_test_orchestrator(mode: str = "adaptive",
                           max_workers: int = 4,
                           work_dir: str = "test_orchestrator") -> TestOrchestrator:
    """
    Create test orchestrator with specified configuration.

    Args:
        mode: Orchestration mode
        max_workers: Maximum parallel workers
        work_dir: Working directory

    Returns:
        Configured test orchestrator
    """
    config = OrchestratorConfig(
        mode=OrchestratorMode(mode),
        max_parallel_workers=max_workers
    )

    return TestOrchestrator(config, Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for test orchestrator."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Test Orchestrator")
    parser.add_argument("--test-paths", nargs="+", required=True, help="Test paths to discover")
    parser.add_argument("--mode", choices=["sequential", "parallel", "adaptive", "ai_optimized"],
                       default="adaptive", help="Orchestration mode")
    parser.add_argument("--workers", type=int, default=4, help="Maximum parallel workers")
    parser.add_argument("--generate-ai", action="store_true", help="Generate AI tests")
    parser.add_argument("--coverage-target", type=float, default=0.8, help="Target coverage")
    parser.add_argument("--work-dir", default="test_orchestrator", help="Working directory")

    args = parser.parse_args()

    # Create orchestrator
    orchestrator = create_test_orchestrator(args.mode, args.workers, args.work_dir)

    try:
        # Discover tests
        tests = await orchestrator.discover_tests(args.test_paths)

        # Generate AI tests if requested
        if args.generate_ai:
            ai_tests = await orchestrator.generate_ai_tests(args.test_paths, args.coverage_target)
            tests.extend(ai_tests)

        # Select optimal tests
        selected_tests = await orchestrator.select_optimal_tests(tests, {})

        # Execute tests
        result = await orchestrator.execute_tests(selected_tests)

        # Print summary
        print(f"\nExecution Summary:")
        print(f"Total Tests: {result.total_tests}")
        print(f"Passed: {result.passed_tests}")
        print(f"Failed: {result.failed_tests}")
        print(f"Success Rate: {result.success_rate:.1%}")
        print(f"Duration: {result.total_duration:.1f}s")
        print(f"Efficiency Score: {result.efficiency_score:.2f}")

        if result.coverage_percentage:
            print(f"Coverage: {result.coverage_percentage:.1f}%")

    finally:
        await orchestrator.cleanup()


if __name__ == "__main__":
    asyncio.run(main())