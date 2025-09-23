"""
Tests for the core test automation framework components.

This module tests the fundamental framework functionality including
test case management, test suites, and the main framework class.
"""

import pytest
import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import Mock, AsyncMock

from tests.framework.core import (
    TestFramework, TestManager, TestCase, TestSuite, TestResult,
    TestStatus, TestType, TestPriority, TestMetadata, test_case
)


class TestTestMetadata:
    """Test TestMetadata class functionality."""

    def test_metadata_creation(self):
        """Test creating test metadata with all fields."""
        now = datetime.now(timezone.utc)
        metadata = TestMetadata(
            test_id="test.example.sample",
            name="sample_test",
            description="A sample test case",
            test_type=TestType.UNIT,
            priority=TestPriority.HIGH,
            tags={"unit", "sample"},
            requirements=["python>=3.8"],
            capabilities=["basic_testing"],
            dependencies=["test.setup"],
            estimated_duration=2.5,
            author="test_author",
            created_at=now,
            updated_at=now,
            version="1.0.0"
        )

        assert metadata.test_id == "test.example.sample"
        assert metadata.test_type == TestType.UNIT
        assert metadata.priority == TestPriority.HIGH
        assert "unit" in metadata.tags
        assert "sample" in metadata.tags

    def test_metadata_serialization(self):
        """Test metadata to_dict and from_dict methods."""
        now = datetime.now(timezone.utc)
        original = TestMetadata(
            test_id="test.serialize",
            name="serialize_test",
            description="Test serialization",
            test_type=TestType.INTEGRATION,
            priority=TestPriority.MEDIUM,
            tags={"serialize", "test"},
            requirements=[],
            capabilities=[],
            dependencies=[],
            estimated_duration=1.0,
            author="test",
            created_at=now,
            updated_at=now,
            version="1.0.0"
        )

        # Convert to dict and back
        data = original.to_dict()
        restored = TestMetadata.from_dict(data)

        assert restored.test_id == original.test_id
        assert restored.test_type == original.test_type
        assert restored.priority == original.priority
        assert restored.tags == original.tags


class TestTestCase:
    """Test TestCase class functionality."""

    @pytest.fixture
    def sample_metadata(self):
        """Provide sample test metadata."""
        return TestMetadata(
            test_id="test.sample",
            name="sample_test",
            description="Sample test",
            test_type=TestType.UNIT,
            priority=TestPriority.MEDIUM,
            tags={"test"},
            requirements=[],
            capabilities=[],
            dependencies=[],
            estimated_duration=1.0,
            author="test",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            version="1.0.0"
        )

    @pytest.fixture
    def sample_test_function(self):
        """Provide sample test function."""
        def test_function():
            assert True
        return test_function

    def test_test_case_creation(self, sample_metadata, sample_test_function):
        """Test creating a test case."""
        test_case = TestCase(sample_metadata, sample_test_function)

        assert test_case.metadata == sample_metadata
        assert test_case.test_function == sample_test_function
        assert len(test_case.execution_history) == 0

    @pytest.mark.asyncio
    async def test_test_case_execution_success(self, sample_metadata, sample_test_function):
        """Test successful test case execution."""
        test_case = TestCase(sample_metadata, sample_test_function)

        result = await test_case.execute()

        assert result.status == TestStatus.PASSED
        assert result.duration > 0
        assert result.error is None
        assert len(test_case.execution_history) == 1

    @pytest.mark.asyncio
    async def test_test_case_execution_failure(self, sample_metadata):
        """Test failed test case execution."""
        def failing_test():
            raise AssertionError("Test failed")

        test_case = TestCase(sample_metadata, failing_test)

        result = await test_case.execute()

        assert result.status == TestStatus.FAILED
        assert result.error is not None
        assert "Test failed" in result.error

    @pytest.mark.asyncio
    async def test_async_test_case_execution(self, sample_metadata):
        """Test async test case execution."""
        async def async_test():
            await asyncio.sleep(0.01)
            assert True

        test_case = TestCase(sample_metadata, async_test)

        result = await test_case.execute()

        assert result.status == TestStatus.PASSED
        assert result.duration >= 0.01

    def test_flakiness_score_calculation(self, sample_metadata, sample_test_function):
        """Test flakiness score calculation."""
        test_case = TestCase(sample_metadata, sample_test_function)

        # No history = 0 flakiness
        assert test_case.get_flakiness_score() == 0.0

        # Add some results
        now = datetime.now(timezone.utc)
        for i in range(10):
            status = TestStatus.FAILED if i % 3 == 0 else TestStatus.PASSED
            result = TestResult(
                test_id=f"exec_{i}",
                status=status,
                duration=1.0,
                start_time=now,
                end_time=now,
                output="test output"
            )
            test_case.execution_history.append(result)

        flakiness = test_case.get_flakiness_score()
        assert 0.0 <= flakiness <= 1.0
        # Should be around 0.4 (4 failures out of 10)
        assert 0.3 <= flakiness <= 0.5


class TestTestSuite:
    """Test TestSuite class functionality."""

    @pytest.fixture
    def sample_suite(self):
        """Provide sample test suite."""
        return TestSuite("sample_suite", "A sample test suite")

    @pytest.fixture
    def sample_test_cases(self):
        """Provide sample test cases."""
        test_cases = []
        for i in range(3):
            metadata = TestMetadata(
                test_id=f"test.suite.test_{i}",
                name=f"test_{i}",
                description=f"Test case {i}",
                test_type=TestType.UNIT,
                priority=TestPriority.MEDIUM,
                tags={f"test_{i}"},
                requirements=[],
                capabilities=[],
                dependencies=[],
                estimated_duration=1.0,
                author="test",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
                version="1.0.0"
            )

            def test_func():
                assert True

            test_cases.append(TestCase(metadata, test_func))

        return test_cases

    def test_suite_creation(self, sample_suite):
        """Test creating a test suite."""
        assert sample_suite.name == "sample_suite"
        assert sample_suite.description == "A sample test suite"
        assert len(sample_suite.test_cases) == 0

    def test_add_remove_tests(self, sample_suite, sample_test_cases):
        """Test adding and removing tests from suite."""
        # Add tests
        for test_case in sample_test_cases:
            sample_suite.add_test(test_case)

        assert len(sample_suite.test_cases) == 3

        # Remove test
        sample_suite.remove_test("test.suite.test_1")
        assert len(sample_suite.test_cases) == 2
        assert "test.suite.test_1" not in sample_suite.test_cases

    def test_get_tests_by_type(self, sample_suite):
        """Test filtering tests by type."""
        # Create tests with different types
        unit_metadata = TestMetadata(
            test_id="test.unit",
            name="unit_test",
            description="Unit test",
            test_type=TestType.UNIT,
            priority=TestPriority.MEDIUM,
            tags=set(),
            requirements=[],
            capabilities=[],
            dependencies=[],
            estimated_duration=1.0,
            author="test",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            version="1.0.0"
        )

        integration_metadata = TestMetadata(
            test_id="test.integration",
            name="integration_test",
            description="Integration test",
            test_type=TestType.INTEGRATION,
            priority=TestPriority.MEDIUM,
            tags=set(),
            requirements=[],
            capabilities=[],
            dependencies=[],
            estimated_duration=2.0,
            author="test",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            version="1.0.0"
        )

        def test_func():
            pass

        unit_test = TestCase(unit_metadata, test_func)
        integration_test = TestCase(integration_metadata, test_func)

        sample_suite.add_test(unit_test)
        sample_suite.add_test(integration_test)

        # Filter by type
        unit_tests = sample_suite.get_tests_by_type(TestType.UNIT)
        integration_tests = sample_suite.get_tests_by_type(TestType.INTEGRATION)

        assert len(unit_tests) == 1
        assert len(integration_tests) == 1
        assert unit_tests[0].metadata.test_type == TestType.UNIT

    def test_get_tests_by_tags(self, sample_suite, sample_test_cases):
        """Test filtering tests by tags."""
        # Add tests with different tags
        for test_case in sample_test_cases:
            sample_suite.add_test(test_case)

        # Filter by tag
        filtered = sample_suite.get_tests_by_tags({"test_1"})
        assert len(filtered) == 1
        assert "test_1" in filtered[0].metadata.tags

    @pytest.mark.asyncio
    async def test_execute_all_tests(self, sample_suite, sample_test_cases):
        """Test executing all tests in suite."""
        for test_case in sample_test_cases:
            sample_suite.add_test(test_case)

        results = await sample_suite.execute_all()

        assert len(results) == 3
        assert all(r.status == TestStatus.PASSED for r in results)


class TestTestManager:
    """Test TestManager class functionality."""

    @pytest.fixture
    def test_manager(self, tmp_path):
        """Provide test manager instance."""
        config = {'results_dir': str(tmp_path / "results")}
        return TestManager(config)

    def test_manager_creation(self, test_manager, tmp_path):
        """Test creating test manager."""
        assert test_manager.config['results_dir'] == str(tmp_path / "results")
        assert len(test_manager.suites) == 0
        assert test_manager.results_storage.exists()

    def test_register_suite(self, test_manager):
        """Test registering test suite."""
        suite = TestSuite("test_suite", "Test suite")
        test_manager.register_suite(suite)

        assert "test_suite" in test_manager.suites
        assert test_manager.get_suite("test_suite") == suite

    def test_save_load_results(self, test_manager):
        """Test saving and loading test results."""
        # Create test results
        now = datetime.now(timezone.utc)
        results = [
            TestResult(
                test_id="test_1",
                status=TestStatus.PASSED,
                duration=1.0,
                start_time=now,
                end_time=now + timedelta(seconds=1),
                output="Test passed"
            ),
            TestResult(
                test_id="test_2",
                status=TestStatus.FAILED,
                duration=2.0,
                start_time=now,
                end_time=now + timedelta(seconds=2),
                output="Test failed",
                error="Assertion error"
            )
        ]

        # Save results
        filename = "test_results.json"
        test_manager.save_results(results, filename)

        # Load results
        loaded_results = test_manager.load_results(filename)

        assert len(loaded_results) == 2
        assert loaded_results[0].test_id == "test_1"
        assert loaded_results[0].status == TestStatus.PASSED
        assert loaded_results[1].status == TestStatus.FAILED
        assert loaded_results[1].error == "Assertion error"


class TestTestFramework:
    """Test TestFramework class functionality."""

    @pytest.fixture
    def test_framework(self, tmp_path):
        """Provide test framework instance."""
        config = {'results_dir': str(tmp_path / "framework_results")}
        return TestFramework(config)

    def test_framework_creation(self, test_framework):
        """Test creating test framework."""
        assert test_framework.config is not None
        assert test_framework.manager is not None

    def test_register_test(self, test_framework):
        """Test registering test with framework."""
        metadata = TestMetadata(
            test_id="test.framework.register",
            name="register_test",
            description="Test registration",
            test_type=TestType.UNIT,
            priority=TestPriority.MEDIUM,
            tags={"framework"},
            requirements=[],
            capabilities=[],
            dependencies=[],
            estimated_duration=1.0,
            author="test",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            version="1.0.0"
        )

        def test_function():
            assert True

        test_case = test_framework.register_test(test_function, metadata)

        assert test_case.metadata == metadata
        assert test_case.test_function == test_function

        # Check that suite was created
        assert "unit" in test_framework.manager.suites
        suite = test_framework.manager.suites["unit"]
        assert metadata.test_id in suite.test_cases

    def test_get_test_statistics(self, test_framework):
        """Test getting framework statistics."""
        # Register some tests
        for i in range(5):
            metadata = TestMetadata(
                test_id=f"test.stats.{i}",
                name=f"stats_test_{i}",
                description=f"Stats test {i}",
                test_type=TestType.UNIT if i < 3 else TestType.INTEGRATION,
                priority=TestPriority.HIGH if i < 2 else TestPriority.MEDIUM,
                tags={f"stats_{i}"},
                requirements=[],
                capabilities=[],
                dependencies=[],
                estimated_duration=1.0,
                author="test",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
                version="1.0.0"
            )

            def test_func():
                pass

            test_framework.register_test(test_func, metadata)

        stats = test_framework.get_test_statistics()

        assert stats['total_tests'] == 5
        assert stats['tests_by_type']['unit'] == 3
        assert stats['tests_by_type']['integration'] == 2
        assert stats['tests_by_priority'][TestPriority.HIGH.value] == 2
        assert stats['tests_by_priority'][TestPriority.MEDIUM.value] == 3


class TestTestCaseDecorator:
    """Test the @test_case decorator functionality."""

    def test_decorator_basic_usage(self):
        """Test basic decorator usage."""
        @test_case(
            test_type=TestType.UNIT,
            priority=TestPriority.HIGH,
            description="Test decorator"
        )
        def sample_test():
            """Sample test function."""
            pass

        # Check that metadata was attached
        assert hasattr(sample_test, '_test_metadata')
        metadata = sample_test._test_metadata

        assert metadata.test_id == f"{sample_test.__module__}.{sample_test.__name__}"
        assert metadata.name == "sample_test"
        assert metadata.test_type == TestType.UNIT
        assert metadata.priority == TestPriority.HIGH
        assert metadata.description == "Test decorator"

    def test_decorator_with_defaults(self):
        """Test decorator with default values."""
        @test_case()
        def default_test():
            """Test with defaults."""
            pass

        metadata = default_test._test_metadata

        assert metadata.test_type == TestType.UNIT
        assert metadata.priority == TestPriority.MEDIUM
        assert metadata.estimated_duration == 1.0
        assert len(metadata.tags) == 0

    def test_decorator_with_all_options(self):
        """Test decorator with all options specified."""
        @test_case(
            test_type=TestType.INTEGRATION,
            priority=TestPriority.CRITICAL,
            tags={"integration", "api"},
            requirements=["database", "redis"],
            capabilities=["http_client"],
            dependencies=["test_setup"],
            estimated_duration=5.0,
            description="Comprehensive test"
        )
        def comprehensive_test():
            """Test with all options."""
            pass

        metadata = comprehensive_test._test_metadata

        assert metadata.test_type == TestType.INTEGRATION
        assert metadata.priority == TestPriority.CRITICAL
        assert "integration" in metadata.tags
        assert "api" in metadata.tags
        assert "database" in metadata.requirements
        assert "http_client" in metadata.capabilities
        assert "test_setup" in metadata.dependencies
        assert metadata.estimated_duration == 5.0
        assert metadata.description == "Comprehensive test"