"""
Nova Forge Integration Test Orchestrator

Coordinates cross-service integration testing with parallel execution,
dynamic discovery, and comprehensive reporting.
"""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID, uuid4

import aiohttp
import pytest
from pydantic import BaseModel


class TestStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


class ServiceHealth(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class ServiceEndpoint:
    """Represents a service endpoint for testing."""
    name: str
    base_url: str
    health_path: str = "/health"
    auth_required: bool = False
    timeout: float = 30.0
    retries: int = 3


@dataclass
class TestCase:
    """Individual integration test case."""
    id: UUID = field(default_factory=uuid4)
    name: str = ""
    description: str = ""
    services: List[str] = field(default_factory=list)
    dependencies: Set[UUID] = field(default_factory=set)
    status: TestStatus = TestStatus.PENDING
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TestSuite:
    """Collection of related test cases."""
    id: UUID = field(default_factory=uuid4)
    name: str = ""
    description: str = ""
    test_cases: List[TestCase] = field(default_factory=list)
    setup_hooks: List[callable] = field(default_factory=list)
    teardown_hooks: List[callable] = field(default_factory=list)


class TestOrchestrator:
    """
    Orchestrates integration testing across Nova Forge services.

    Features:
    - Service discovery and health checking
    - Parallel test execution with dependency resolution
    - Real-time status tracking and logging
    - Comprehensive test reporting
    - Failure isolation and retry logic
    """

    def __init__(self, max_workers: int = 10, default_timeout: float = 300.0):
        self.max_workers = max_workers
        self.default_timeout = default_timeout
        self.logger = logging.getLogger(__name__)

        # Service registry
        self.services: Dict[str, ServiceEndpoint] = {}
        self.service_health: Dict[str, ServiceHealth] = {}

        # Test management
        self.test_suites: Dict[UUID, TestSuite] = {}
        self.test_cases: Dict[UUID, TestCase] = {}
        self.execution_queue: List[UUID] = []

        # Execution state
        self.running_tests: Set[UUID] = set()
        self.completed_tests: Set[UUID] = set()
        self.failed_tests: Set[UUID] = set()

        # HTTP session for API calls
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.default_timeout)
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()

    def register_service(self, service: ServiceEndpoint) -> None:
        """Register a service endpoint for testing."""
        self.services[service.name] = service
        self.service_health[service.name] = ServiceHealth.UNKNOWN
        self.logger.info(f"Registered service: {service.name} at {service.base_url}")

    def register_default_services(self) -> None:
        """Register default Nova Forge services."""
        services = [
            ServiceEndpoint(
                name="forge_orchestrator",
                base_url="http://localhost:8100",
                health_path="/health",
                auth_required=True
            ),
            ServiceEndpoint(
                name="ui_frontend",
                base_url="http://localhost:3000",
                health_path="/api/health",
                auth_required=False
            ),
            ServiceEndpoint(
                name="connector_registry",
                base_url="http://localhost:8200",
                health_path="/health"
            ),
            ServiceEndpoint(
                name="task_queue",
                base_url="http://localhost:6379",
                health_path="/ping"
            )
        ]

        for service in services:
            self.register_service(service)

    async def check_service_health(self, service_name: str) -> ServiceHealth:
        """Check health status of a specific service."""
        if service_name not in self.services:
            self.logger.warning(f"Service not registered: {service_name}")
            return ServiceHealth.UNKNOWN

        service = self.services[service_name]

        try:
            if not self.session:
                raise RuntimeError("Session not initialized")

            async with self.session.get(
                f"{service.base_url}{service.health_path}"
            ) as response:
                if response.status == 200:
                    health = ServiceHealth.HEALTHY
                elif response.status in [503, 502, 504]:
                    health = ServiceHealth.DEGRADED
                else:
                    health = ServiceHealth.UNHEALTHY

        except Exception as e:
            self.logger.error(f"Health check failed for {service_name}: {e}")
            health = ServiceHealth.UNHEALTHY

        self.service_health[service_name] = health
        return health

    async def check_all_services(self) -> Dict[str, ServiceHealth]:
        """Check health of all registered services concurrently."""
        tasks = []
        for service_name in self.services:
            tasks.append(self.check_service_health(service_name))

        health_results = await asyncio.gather(*tasks, return_exceptions=True)

        result = {}
        for service_name, health in zip(self.services.keys(), health_results):
            if isinstance(health, Exception):
                result[service_name] = ServiceHealth.UNKNOWN
                self.logger.error(f"Health check error for {service_name}: {health}")
            else:
                result[service_name] = health

        return result

    def create_test_suite(self, name: str, description: str = "") -> TestSuite:
        """Create a new test suite."""
        suite = TestSuite(name=name, description=description)
        self.test_suites[suite.id] = suite
        return suite

    def add_test_case(self, suite_id: UUID, test_case: TestCase) -> None:
        """Add a test case to a suite."""
        if suite_id not in self.test_suites:
            raise ValueError(f"Test suite {suite_id} not found")

        self.test_suites[suite_id].test_cases.append(test_case)
        self.test_cases[test_case.id] = test_case

    def resolve_dependencies(self) -> List[UUID]:
        """
        Resolve test case dependencies using topological sort.
        Returns execution order that respects dependencies.
        """
        # Build dependency graph
        graph = {}
        in_degree = {}

        for test_id, test_case in self.test_cases.items():
            graph[test_id] = list(test_case.dependencies)
            in_degree[test_id] = len(test_case.dependencies)

        # Topological sort using Kahn's algorithm
        queue = [test_id for test_id, degree in in_degree.items() if degree == 0]
        execution_order = []

        while queue:
            current = queue.pop(0)
            execution_order.append(current)

            # Update dependencies
            for test_id, dependencies in graph.items():
                if current in dependencies:
                    dependencies.remove(current)
                    in_degree[test_id] -= 1
                    if in_degree[test_id] == 0:
                        queue.append(test_id)

        # Check for circular dependencies
        if len(execution_order) != len(self.test_cases):
            remaining = set(self.test_cases.keys()) - set(execution_order)
            raise ValueError(f"Circular dependency detected in tests: {remaining}")

        return execution_order

    async def execute_test_case(self, test_case: TestCase) -> TestCase:
        """Execute a single test case."""
        test_case.status = TestStatus.RUNNING
        test_case.start_time = datetime.utcnow()
        self.running_tests.add(test_case.id)

        try:
            # Pre-flight checks
            for service_name in test_case.services:
                health = await self.check_service_health(service_name)
                if health == ServiceHealth.UNHEALTHY:
                    raise RuntimeError(f"Service {service_name} is unhealthy")

            # Execute test logic (placeholder - will be expanded)
            await self._run_test_logic(test_case)

            test_case.status = TestStatus.PASSED
            test_case.logs.append(f"Test passed at {datetime.utcnow()}")

        except Exception as e:
            test_case.status = TestStatus.FAILED
            test_case.error = str(e)
            test_case.logs.append(f"Test failed: {e}")
            self.failed_tests.add(test_case.id)
            self.logger.error(f"Test {test_case.name} failed: {e}")

        finally:
            test_case.end_time = datetime.utcnow()
            self.running_tests.remove(test_case.id)
            self.completed_tests.add(test_case.id)

        return test_case

    async def _run_test_logic(self, test_case: TestCase) -> None:
        """
        Execute the actual test logic.
        This is a placeholder that will be expanded with specific test implementations.
        """
        # Simulate test execution
        await asyncio.sleep(0.1)

        # Log test execution
        test_case.logs.append(f"Executing test: {test_case.name}")
        test_case.logs.append(f"Testing services: {', '.join(test_case.services)}")

        # Add test metadata
        test_case.metadata.update({
            "execution_host": "localhost",
            "test_framework": "pytest-asyncio",
            "services_tested": test_case.services
        })

    async def execute_test_suite(self, suite_id: UUID) -> Dict[str, Any]:
        """Execute all tests in a suite with dependency resolution."""
        if suite_id not in self.test_suites:
            raise ValueError(f"Test suite {suite_id} not found")

        suite = self.test_suites[suite_id]

        # Setup hooks
        for hook in suite.setup_hooks:
            await hook() if asyncio.iscoroutinefunction(hook) else hook()

        try:
            # Resolve execution order
            execution_order = self.resolve_dependencies()

            # Filter to only tests in this suite
            suite_test_ids = {tc.id for tc in suite.test_cases}
            suite_execution_order = [tid for tid in execution_order if tid in suite_test_ids]

            # Execute tests with limited parallelism
            semaphore = asyncio.Semaphore(self.max_workers)

            async def execute_with_semaphore(test_id: UUID):
                async with semaphore:
                    return await self.execute_test_case(self.test_cases[test_id])

            # Execute tests
            tasks = [execute_with_semaphore(test_id) for test_id in suite_execution_order]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            passed = sum(1 for r in results if isinstance(r, TestCase) and r.status == TestStatus.PASSED)
            failed = sum(1 for r in results if isinstance(r, TestCase) and r.status == TestStatus.FAILED)
            errors = sum(1 for r in results if isinstance(r, Exception))

            return {
                "suite_id": suite_id,
                "suite_name": suite.name,
                "total_tests": len(suite_execution_order),
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "success_rate": passed / len(suite_execution_order) if suite_execution_order else 0,
                "execution_time": (datetime.utcnow() - min(
                    tc.start_time for tc in suite.test_cases if tc.start_time
                )).total_seconds() if suite.test_cases else 0
            }

        finally:
            # Teardown hooks
            for hook in suite.teardown_hooks:
                try:
                    await hook() if asyncio.iscoroutinefunction(hook) else hook()
                except Exception as e:
                    self.logger.error(f"Teardown hook failed: {e}")

    async def execute_all_tests(self) -> Dict[str, Any]:
        """Execute all registered test suites."""
        start_time = datetime.utcnow()

        # Pre-flight service health check
        health_status = await self.check_all_services()
        unhealthy_services = [
            name for name, health in health_status.items()
            if health == ServiceHealth.UNHEALTHY
        ]

        if unhealthy_services:
            self.logger.warning(f"Unhealthy services detected: {unhealthy_services}")

        # Execute all suites
        suite_results = []
        for suite_id in self.test_suites:
            try:
                result = await self.execute_test_suite(suite_id)
                suite_results.append(result)
            except Exception as e:
                self.logger.error(f"Suite {suite_id} execution failed: {e}")
                suite_results.append({
                    "suite_id": suite_id,
                    "error": str(e),
                    "total_tests": 0,
                    "passed": 0,
                    "failed": 0,
                    "errors": 1
                })

        # Aggregate results
        total_tests = sum(r.get("total_tests", 0) for r in suite_results)
        total_passed = sum(r.get("passed", 0) for r in suite_results)
        total_failed = sum(r.get("failed", 0) for r in suite_results)
        total_errors = sum(r.get("errors", 0) for r in suite_results)

        end_time = datetime.utcnow()

        return {
            "execution_id": uuid4(),
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "duration_seconds": (end_time - start_time).total_seconds(),
            "service_health": health_status,
            "suite_results": suite_results,
            "summary": {
                "total_suites": len(suite_results),
                "total_tests": total_tests,
                "passed": total_passed,
                "failed": total_failed,
                "errors": total_errors,
                "success_rate": total_passed / total_tests if total_tests > 0 else 0,
                "status": "PASSED" if total_failed == 0 and total_errors == 0 else "FAILED"
            }
        }

    def get_execution_status(self) -> Dict[str, Any]:
        """Get current execution status."""
        return {
            "total_tests": len(self.test_cases),
            "running": len(self.running_tests),
            "completed": len(self.completed_tests),
            "failed": len(self.failed_tests),
            "pending": len(self.test_cases) - len(self.completed_tests),
            "service_health": dict(self.service_health)
        }