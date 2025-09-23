"""
Integration test configuration and shared fixtures.

Provides common fixtures and configuration for all integration tests.
"""

import os
import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, create_engine
from testcontainers.postgres import PostgresContainer

from forge_orchestrator.app import app
from forge_orchestrator.persistence import ForgeSessionManager, TaskRepository, init_db


# Test configuration
pytest_plugins = ["pytest_asyncio"]


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    import asyncio
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="module")
async def client():
    """Legacy client fixture for backward compatibility."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


@pytest.fixture(scope="session")
def postgres_container():
    """PostgreSQL container for integration tests."""
    if os.getenv("SKIP_POSTGRES_TESTS", "false").lower() == "true":
        pytest.skip("PostgreSQL tests skipped (SKIP_POSTGRES_TESTS=true)")

    with PostgresContainer("postgres:15") as postgres:
        yield postgres


@pytest.fixture
def sample_task_data():
    """Sample task data for testing."""
    import uuid
    return {
        "task_id": f"test-{uuid.uuid4()}",
        "description": "Sample test task",
        "required_capabilities": ["planning", "building"],
        "metadata": {"test": True, "created_by": "pytest"}
    }


def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "postgres: marks tests that require PostgreSQL"
    )
    config.addinivalue_line(
        "markers", "performance: marks performance/benchmark tests"
    )
    config.addinivalue_line(
        "markers", "websocket: marks WebSocket-related tests"
    )
