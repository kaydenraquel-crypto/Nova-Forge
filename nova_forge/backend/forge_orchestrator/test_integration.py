#!/usr/bin/env python3
"""Integration test for test orchestration service."""

import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from forge_orchestrator.persistence import ForgeSessionManager, create_engine_from_settings
from forge_orchestrator.config import get_settings
from testing.dependencies import initialize_test_services, get_test_service
from testing.schemas import TestSuiteCreate, TestExecutionCreate

async def main():
    """Test the basic test orchestration functionality."""

    print("Starting test orchestration integration test...")

    # Setup
    settings = get_settings()
    engine = create_engine_from_settings(settings)
    session_manager = ForgeSessionManager(engine)

    # Initialize test services
    initialize_test_services(session_manager, redis_client=None)

    try:
        # Get the test service
        test_service = get_test_service()
        print("✓ Test service initialized successfully")

        # Create a test suite
        test_suite_data = TestSuiteCreate(
            name="Sample Integration Test Suite",
            description="A simple test suite for integration testing",
            tags=["integration", "sample"],
            test_cases=["test_example.py::test_basic", "test_example.py::test_advanced"],
            parallel_execution=False,
            timeout_seconds=300,
            retry_count=1
        )

        test_suite = await test_service.create_test_suite(test_suite_data)
        print(f"✓ Test suite created with ID: {test_suite.id}")

        # List test suites
        test_suites = await test_service.list_test_suites(limit=10)
        print(f"✓ Found {len(test_suites)} test suite(s)")

        # Create a test execution
        execution_data = TestExecutionCreate(
            test_suite_id=test_suite.id,
            environment_id=None,
            configuration={"test_mode": "integration"},
            parameters={"verbose": True},
            tags=["automated"],
            triggered_by="integration_test",
            env_metadata={"test_run": "integration"}
        )

        execution = await test_service.create_test_execution(execution_data)
        print(f"✓ Test execution created with ID: {execution.execution_id}")

        # Get execution details
        execution_details = await test_service.get_test_execution(execution.execution_id)
        if execution_details:
            print(f"✓ Execution status: {execution_details.status}")

        # Get queue status
        queue_status = await test_service.get_queue_status()
        print(f"✓ Queue status: {queue_status.pending_count} pending, {queue_status.running_count} running")

        print("\n✅ All integration tests passed!")
        return True

    except Exception as e:
        print(f"\n❌ Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)