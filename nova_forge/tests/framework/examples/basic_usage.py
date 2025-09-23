"""
Basic usage examples for the Nova Forge Test Automation Framework.

This module demonstrates fundamental usage patterns and best practices
for integrating with the test automation framework.
"""

import asyncio
from datetime import datetime, timezone
from pathlib import Path

# Import framework components
from tests.framework import (
    TestFramework, TestOrchestrator, test_case,
    TestType, TestPriority, ExecutionConfig, ExecutionMode,
    SelectionCriteria, SelectionStrategy
)
from tests.framework.generators import TestDataFactory, TestDataSchema, FieldSpec, DataType


# Example 1: Basic test registration with metadata
@test_case(
    test_type=TestType.UNIT,
    priority=TestPriority.HIGH,
    tags={"example", "basic", "unit"},
    requirements=["python>=3.8"],
    capabilities=["basic_testing"],
    estimated_duration=1.0,
    description="Basic example of framework test registration"
)
def test_basic_functionality():
    """Example unit test with framework metadata."""
    # Simple test logic
    result = 2 + 2
    assert result == 4, f"Expected 4, got {result}"


@test_case(
    test_type=TestType.INTEGRATION,
    priority=TestPriority.MEDIUM,
    tags={"example", "integration", "async"},
    dependencies=["test_basic_functionality"],
    estimated_duration=3.0,
    description="Async integration test example"
)
async def test_async_functionality():
    """Example async test with framework metadata."""
    # Simulate async operation
    await asyncio.sleep(0.1)

    # Test async result
    result = await async_operation()
    assert result is not None, "Async operation should return a result"


async def async_operation():
    """Mock async operation for testing."""
    await asyncio.sleep(0.05)
    return {"status": "success", "data": {"value": 42}}


# Example 2: Using test data factory
@test_case(
    test_type=TestType.INTEGRATION,
    priority=TestPriority.MEDIUM,
    tags={"example", "data_generation"},
    capabilities=["data_testing"],
    estimated_duration=2.0
)
def test_with_generated_data():
    """Example test using generated test data."""
    # Create data factory
    factory = TestDataFactory(seed=42)

    # Generate task data
    tasks = factory.generate_task_data(count=3)

    # Validate generated data structure
    assert len(tasks) == 3, f"Expected 3 tasks, got {len(tasks)}"

    for task in tasks:
        assert 'task_id' in task, "Task should have task_id"
        assert 'title' in task, "Task should have title"
        assert 'status' in task, "Task should have status"
        assert task['status'] in ['pending', 'running', 'completed', 'failed']


# Example 3: Custom data schema
@test_case(
    test_type=TestType.UNIT,
    priority=TestPriority.MEDIUM,
    tags={"example", "custom_data"},
    estimated_duration=1.5
)
def test_custom_data_schema():
    """Example test with custom data schema."""
    factory = TestDataFactory()

    # Define custom schema
    user_schema = TestDataSchema(
        name="user",
        fields=[
            FieldSpec("user_id", DataType.UUID, required=True),
            FieldSpec("username", DataType.STRING, required=True, min_length=3, max_length=20),
            FieldSpec("email", DataType.EMAIL, required=True),
            FieldSpec("age", DataType.INTEGER, min_value=18, max_value=100),
            FieldSpec("is_active", DataType.BOOLEAN),
            FieldSpec("preferences", DataType.JSON, nullable=True)
        ]
    )

    # Generate data using schema
    users = factory.generate_batch(user_schema, count=5)

    # Validate generated users
    assert len(users) == 5, f"Expected 5 users, got {len(users)}"

    for user in users:
        assert len(user['username']) >= 3, "Username should be at least 3 characters"
        assert '@' in user['email'], "Email should contain @"
        assert 18 <= user['age'] <= 100, "Age should be between 18 and 100"


# Example 4: Framework initialization and basic orchestration
async def example_framework_usage():
    """Example of basic framework usage and orchestration."""

    # Initialize framework
    framework = TestFramework({
        'results_dir': 'example_results',
        'enable_analytics': True
    })
    framework.initialize()

    # Register test functions
    framework.register_test(test_basic_functionality, test_basic_functionality._test_metadata)
    framework.register_test(test_async_functionality, test_async_functionality._test_metadata)
    framework.register_test(test_with_generated_data, test_with_generated_data._test_metadata)
    framework.register_test(test_custom_data_schema, test_custom_data_schema._test_metadata)

    # Get framework statistics
    stats = framework.get_test_statistics()
    print(f"Framework Statistics:")
    print(f"  Total tests: {stats['total_tests']}")
    print(f"  Tests by type: {stats['tests_by_type']}")
    print(f"  Tests by priority: {stats['tests_by_priority']}")

    return framework


# Example 5: Test orchestration with configuration
async def example_orchestration():
    """Example of test orchestration with custom configuration."""

    # Configure test execution
    config = ExecutionConfig(
        mode=ExecutionMode.ADAPTIVE,
        max_workers=4,
        timeout=60.0,
        generate_reports=True,
        collect_artifacts=True
    )

    # Create orchestrator
    orchestrator = TestOrchestrator(config, Path("example_results"))

    # Register tests (in real usage, these would be discovered automatically)
    framework = await example_framework_usage()
    orchestrator.manager = framework.manager

    # Define selection criteria
    criteria = SelectionCriteria(
        strategy=SelectionStrategy.ALL,
        include_tags={"example"},
        max_execution_time=120.0
    )

    # Execute tests
    results = await orchestrator.execute_test_suite(
        suite_name=None,  # Execute all suites
        selection_criteria=criteria
    )

    print(f"\nExecution Results:")
    print(f"  Execution ID: {results['execution_id']}")
    print(f"  Total duration: {results['total_duration']:.2f}s")
    print(f"  Tests executed: {len(results['results'])}")

    # Check results
    passed = sum(1 for r in results['results'] if r['status'] == 'passed')
    failed = sum(1 for r in results['results'] if r['status'] == 'failed')

    print(f"  Tests passed: {passed}")
    print(f"  Tests failed: {failed}")

    return results


# Example 6: Advanced test selection
async def example_intelligent_selection():
    """Example of intelligent test selection based on criteria."""

    # Setup framework and orchestrator
    framework = await example_framework_usage()
    orchestrator = TestOrchestrator()
    orchestrator.manager = framework.manager

    # Example 1: Select only high priority tests
    high_priority_criteria = SelectionCriteria(
        strategy=SelectionStrategy.HIGH_PRIORITY,
        include_priorities={TestPriority.HIGH, TestPriority.CRITICAL}
    )

    # Example 2: Select tests based on tags
    integration_criteria = SelectionCriteria(
        strategy=SelectionStrategy.ALL,
        include_tags={"integration"},
        max_execution_time=60.0
    )

    # Example 3: Smart selection with time constraints
    smart_criteria = SelectionCriteria(
        strategy=SelectionStrategy.SMART_SELECTION,
        max_execution_time=30.0,
        max_test_count=10
    )

    print("Available selection strategies:")
    print("1. High Priority Tests")
    print("2. Integration Tests")
    print("3. Smart Selection")

    # Execute with different criteria
    for i, (name, criteria) in enumerate([
        ("High Priority", high_priority_criteria),
        ("Integration", integration_criteria),
        ("Smart Selection", smart_criteria)
    ], 1):
        print(f"\n{i}. Executing {name} strategy:")

        # Get all test cases
        all_tests = []
        for suite in framework.manager.suites.values():
            all_tests.extend(suite.test_cases.values())

        # Select tests using criteria
        selected_tests = orchestrator.selector.select_tests(all_tests, criteria)

        print(f"   Selected {len(selected_tests)} out of {len(all_tests)} tests")
        for test in selected_tests:
            print(f"   - {test.metadata.name} ({test.metadata.test_type.value})")


# Example 7: Performance monitoring
@test_case(
    test_type=TestType.PERFORMANCE,
    priority=TestPriority.MEDIUM,
    tags={"example", "performance"},
    estimated_duration=5.0
)
def test_performance_example():
    """Example performance test with monitoring."""
    import time

    # Simulate work
    start_time = time.time()

    # Simulate processing
    result = sum(i * i for i in range(1000))

    duration = time.time() - start_time

    # Performance assertions
    assert duration < 1.0, f"Test took too long: {duration:.3f}s"
    assert result > 0, "Calculation should produce positive result"

    return {
        'performance_metrics': {
            'duration': duration,
            'result': result,
            'operations': 1000
        }
    }


# Example 8: Error handling and retry logic
@test_case(
    test_type=TestType.INTEGRATION,
    priority=TestPriority.MEDIUM,
    tags={"example", "error_handling"},
    estimated_duration=2.0
)
def test_with_potential_failure():
    """Example test that might fail and benefit from retry logic."""
    import random

    # Simulate flaky behavior (30% failure rate)
    if random.random() < 0.3:
        raise Exception("Simulated random failure")

    # Normal test logic
    assert True, "Test should pass when no random failure occurs"


# Main execution example
async def main():
    """Main example execution."""
    print("Nova Forge Test Automation Framework - Basic Examples")
    print("=" * 60)

    try:
        # Run basic framework usage example
        print("\n1. Basic Framework Usage:")
        framework = await example_framework_usage()

        # Run orchestration example
        print("\n2. Test Orchestration:")
        results = await example_orchestration()

        # Run intelligent selection example
        print("\n3. Intelligent Test Selection:")
        await example_intelligent_selection()

        print("\n" + "=" * 60)
        print("Examples completed successfully!")

        # Show analytics if available
        if results and 'analysis' in results:
            analysis = results['analysis']
            if 'summary' in analysis:
                summary = analysis['summary']
                print(f"\nFinal Summary:")
                print(f"  Success rate: {summary.get('success_rate', 0):.1f}%")
                print(f"  Average duration: {summary.get('average_duration', 0):.2f}s")

    except Exception as e:
        print(f"\nError running examples: {e}")
        raise


if __name__ == "__main__":
    # Run the examples
    asyncio.run(main())