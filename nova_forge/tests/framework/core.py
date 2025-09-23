"""
Core test automation framework components.

Provides the main TestFramework and TestManager classes that orchestrate
all testing capabilities including test discovery, execution, and reporting.
"""

import asyncio
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union
from dataclasses import dataclass, asdict
from enum import Enum

import pytest
from pydantic import BaseModel


class TestStatus(Enum):
    """Test execution status."""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


class TestType(Enum):
    """Test categorization types."""
    UNIT = "unit"
    INTEGRATION = "integration"
    E2E = "e2e"
    PERFORMANCE = "performance"
    LOAD = "load"
    SECURITY = "security"
    API = "api"
    UI = "ui"


class TestPriority(Enum):
    """Test execution priority levels."""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4


@dataclass
class TestMetadata:
    """Metadata for test cases."""
    test_id: str
    name: str
    description: str
    test_type: TestType
    priority: TestPriority
    tags: Set[str]
    requirements: List[str]
    capabilities: List[str]
    dependencies: List[str]
    estimated_duration: float
    author: str
    created_at: datetime
    updated_at: datetime
    version: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        data = asdict(self)
        data['test_type'] = self.test_type.value
        data['priority'] = self.priority.value
        data['tags'] = list(self.tags)
        data['created_at'] = self.created_at.isoformat()
        data['updated_at'] = self.updated_at.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TestMetadata':
        """Create from dictionary."""
        return cls(
            test_id=data['test_id'],
            name=data['name'],
            description=data['description'],
            test_type=TestType(data['test_type']),
            priority=TestPriority(data['priority']),
            tags=set(data['tags']),
            requirements=data['requirements'],
            capabilities=data['capabilities'],
            dependencies=data['dependencies'],
            estimated_duration=data['estimated_duration'],
            author=data['author'],
            created_at=datetime.fromisoformat(data['created_at']),
            updated_at=datetime.fromisoformat(data['updated_at']),
            version=data['version']
        )


@dataclass
class TestResult:
    """Test execution result."""
    test_id: str
    status: TestStatus
    duration: float
    start_time: datetime
    end_time: datetime
    output: str
    error: Optional[str] = None
    artifacts: List[str] = None
    metrics: Dict[str, Any] = None

    def __post_init__(self):
        if self.artifacts is None:
            self.artifacts = []
        if self.metrics is None:
            self.metrics = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'test_id': self.test_id,
            'status': self.status.value,
            'duration': self.duration,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'output': self.output,
            'error': self.error,
            'artifacts': self.artifacts,
            'metrics': self.metrics
        }


class TestCase:
    """Individual test case with metadata and execution logic."""

    def __init__(self, metadata: TestMetadata, test_function: callable):
        self.metadata = metadata
        self.test_function = test_function
        self.execution_history: List[TestResult] = []

    async def execute(self, context: Dict[str, Any] = None) -> TestResult:
        """Execute the test case."""
        start_time = datetime.now(timezone.utc)
        test_id = f"{self.metadata.test_id}_{uuid.uuid4().hex[:8]}"

        try:
            # Setup test context
            if context is None:
                context = {}

            # Execute test function
            if asyncio.iscoroutinefunction(self.test_function):
                await self.test_function(**context)
            else:
                self.test_function(**context)

            end_time = datetime.now(timezone.utc)
            duration = (end_time - start_time).total_seconds()

            result = TestResult(
                test_id=test_id,
                status=TestStatus.PASSED,
                duration=duration,
                start_time=start_time,
                end_time=end_time,
                output="Test passed successfully"
            )

        except Exception as e:
            end_time = datetime.now(timezone.utc)
            duration = (end_time - start_time).total_seconds()

            result = TestResult(
                test_id=test_id,
                status=TestStatus.FAILED,
                duration=duration,
                start_time=start_time,
                end_time=end_time,
                output=f"Test failed: {str(e)}",
                error=str(e)
            )

        self.execution_history.append(result)
        return result

    def get_flakiness_score(self) -> float:
        """Calculate flakiness score based on execution history."""
        if len(self.execution_history) < 2:
            return 0.0

        recent_results = self.execution_history[-10:]  # Last 10 runs
        failures = sum(1 for r in recent_results if r.status == TestStatus.FAILED)
        return failures / len(recent_results)


class TestSuite:
    """Collection of related test cases."""

    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.test_cases: Dict[str, TestCase] = {}
        self.metadata: Dict[str, Any] = {}

    def add_test(self, test_case: TestCase):
        """Add a test case to the suite."""
        self.test_cases[test_case.metadata.test_id] = test_case

    def remove_test(self, test_id: str):
        """Remove a test case from the suite."""
        if test_id in self.test_cases:
            del self.test_cases[test_id]

    def get_tests_by_type(self, test_type: TestType) -> List[TestCase]:
        """Get tests filtered by type."""
        return [tc for tc in self.test_cases.values()
                if tc.metadata.test_type == test_type]

    def get_tests_by_tags(self, tags: Set[str]) -> List[TestCase]:
        """Get tests filtered by tags."""
        return [tc for tc in self.test_cases.values()
                if tags.intersection(tc.metadata.tags)]

    async def execute_all(self, context: Dict[str, Any] = None) -> List[TestResult]:
        """Execute all tests in the suite."""
        results = []
        for test_case in self.test_cases.values():
            result = await test_case.execute(context)
            results.append(result)
        return results


class TestManager:
    """Manages test suites, execution, and results."""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.suites: Dict[str, TestSuite] = {}
        self.results_storage = Path(self.config.get('results_dir', 'test_results'))
        self.results_storage.mkdir(exist_ok=True)

    def register_suite(self, suite: TestSuite):
        """Register a test suite."""
        self.suites[suite.name] = suite

    def get_suite(self, name: str) -> Optional[TestSuite]:
        """Get a test suite by name."""
        return self.suites.get(name)

    def discover_tests(self, directory: Path) -> List[TestCase]:
        """Discover tests from a directory using pytest discovery."""
        # This would integrate with pytest's test discovery
        # For now, return empty list as placeholder
        return []

    def save_results(self, results: List[TestResult], filename: str = None):
        """Save test results to file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"test_results_{timestamp}.json"

        filepath = self.results_storage / filename
        results_data = [result.to_dict() for result in results]

        with open(filepath, 'w') as f:
            json.dump(results_data, f, indent=2)

    def load_results(self, filename: str) -> List[TestResult]:
        """Load test results from file."""
        filepath = self.results_storage / filename

        with open(filepath, 'r') as f:
            results_data = json.load(f)

        results = []
        for data in results_data:
            result = TestResult(
                test_id=data['test_id'],
                status=TestStatus(data['status']),
                duration=data['duration'],
                start_time=datetime.fromisoformat(data['start_time']),
                end_time=datetime.fromisoformat(data['end_time']),
                output=data['output'],
                error=data.get('error'),
                artifacts=data.get('artifacts', []),
                metrics=data.get('metrics', {})
            )
            results.append(result)

        return results


class TestFramework:
    """Main test automation framework class."""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.manager = TestManager(config)
        self.execution_context: Dict[str, Any] = {}

    def initialize(self):
        """Initialize the test framework."""
        # Setup logging, monitoring, etc.
        pass

    def register_test(self,
                     test_function: callable,
                     metadata: TestMetadata) -> TestCase:
        """Register a new test case."""
        test_case = TestCase(metadata, test_function)

        # Find or create appropriate suite
        suite_name = metadata.tags.intersection({'unit', 'integration', 'e2e'})
        if not suite_name:
            suite_name = {metadata.test_type.value}

        suite_name = list(suite_name)[0]

        if suite_name not in self.manager.suites:
            suite = TestSuite(suite_name, f"Auto-generated suite for {suite_name} tests")
            self.manager.register_suite(suite)

        self.manager.suites[suite_name].add_test(test_case)
        return test_case

    def get_test_statistics(self) -> Dict[str, Any]:
        """Get comprehensive test statistics."""
        stats = {
            'total_suites': len(self.manager.suites),
            'total_tests': 0,
            'tests_by_type': {},
            'tests_by_priority': {},
            'flaky_tests': []
        }

        for suite in self.manager.suites.values():
            stats['total_tests'] += len(suite.test_cases)

            for test_case in suite.test_cases.values():
                test_type = test_case.metadata.test_type.value
                priority = test_case.metadata.priority.value

                stats['tests_by_type'][test_type] = stats['tests_by_type'].get(test_type, 0) + 1
                stats['tests_by_priority'][priority] = stats['tests_by_priority'].get(priority, 0) + 1

                # Check for flaky tests
                flakiness = test_case.get_flakiness_score()
                if flakiness > 0.2:  # More than 20% failure rate
                    stats['flaky_tests'].append({
                        'test_id': test_case.metadata.test_id,
                        'flakiness_score': flakiness,
                        'recent_runs': len(test_case.execution_history)
                    })

        return stats


# Test registration decorator
def test_case(test_type: TestType = TestType.UNIT,
              priority: TestPriority = TestPriority.MEDIUM,
              tags: Set[str] = None,
              requirements: List[str] = None,
              capabilities: List[str] = None,
              dependencies: List[str] = None,
              estimated_duration: float = 1.0,
              description: str = ""):
    """Decorator to register test cases with metadata."""

    def decorator(func):
        # Generate test metadata
        metadata = TestMetadata(
            test_id=f"{func.__module__}.{func.__name__}",
            name=func.__name__,
            description=description or func.__doc__ or "No description provided",
            test_type=test_type,
            priority=priority,
            tags=tags or set(),
            requirements=requirements or [],
            capabilities=capabilities or [],
            dependencies=dependencies or [],
            estimated_duration=estimated_duration,
            author="system",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            version="1.0.0"
        )

        # Store metadata on function for later registration
        func._test_metadata = metadata
        return func

    return decorator