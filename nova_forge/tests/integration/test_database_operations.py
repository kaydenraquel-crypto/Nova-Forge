"""
Comprehensive database integration tests using testcontainers.

Tests database operations with both SQLite (dev) and PostgreSQL (prod) backends.
"""

import os
import uuid
from datetime import UTC, datetime
from typing import AsyncGenerator, Generator

import pytest
from sqlalchemy import Engine, create_engine
from sqlmodel import Session
from testcontainers.postgres import PostgresContainer

from forge_orchestrator.persistence import (
    CheckpointRepository,
    ForgeSessionManager,
    TaskRepository,
    init_db,
)
from forge_orchestrator.persistence.models import (
    ConnectorRunModel,
    ForgeRunModel,
    LangGraphCheckpointModel,
    TaskModel,
)
from forge_orchestrator.schemas import TaskCreate, TaskStatus


@pytest.fixture(scope="session")
def postgres_container() -> Generator[PostgresContainer, None, None]:
    """Start a PostgreSQL container for testing."""
    with PostgresContainer("postgres:15") as postgres:
        yield postgres


@pytest.fixture(scope="session")
def postgres_engine(postgres_container: PostgresContainer) -> Engine:
    """Create PostgreSQL engine for testing."""
    connection_url = postgres_container.get_connection_url()
    engine = create_engine(connection_url)
    init_db(engine)
    return engine


@pytest.fixture(scope="session")
def sqlite_engine() -> Engine:
    """Create SQLite engine for testing."""
    # Use in-memory SQLite for tests
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture(params=["sqlite", "postgres"])
def db_engine(request, sqlite_engine: Engine, postgres_engine: Engine) -> Engine:
    """Parameterized fixture to test both SQLite and PostgreSQL."""
    if request.param == "sqlite":
        return sqlite_engine
    return postgres_engine


@pytest.fixture
async def session_manager(db_engine: Engine) -> AsyncGenerator[ForgeSessionManager, None]:
    """Create session manager for tests."""
    manager = ForgeSessionManager(db_engine)
    yield manager


@pytest.fixture
async def task_repository(session_manager: ForgeSessionManager) -> TaskRepository:
    """Create task repository for tests."""
    return TaskRepository(session_manager)


@pytest.fixture
async def checkpoint_repository(session_manager: ForgeSessionManager) -> CheckpointRepository:
    """Create checkpoint repository for tests."""
    return CheckpointRepository(session_manager)


class TestDatabaseConnection:
    """Test database connectivity and basic operations."""

    @pytest.mark.asyncio
    async def test_database_connection_sqlite(self, sqlite_engine: Engine):
        """Test SQLite database connection."""
        with Session(sqlite_engine) as session:
            # Test basic query
            result = session.execute("SELECT 1").scalar()
            assert result == 1

    @pytest.mark.asyncio
    async def test_database_connection_postgres(self, postgres_engine: Engine):
        """Test PostgreSQL database connection."""
        with Session(postgres_engine) as session:
            # Test basic query
            result = session.execute("SELECT 1").scalar()
            assert result == 1

    @pytest.mark.asyncio
    async def test_table_creation(self, db_engine: Engine):
        """Test that all required tables are created."""
        with Session(db_engine) as session:
            # Check that our main tables exist
            if db_engine.dialect.name == "sqlite":
                tables_query = "SELECT name FROM sqlite_master WHERE type='table'"
            else:
                tables_query = "SELECT tablename FROM pg_tables WHERE schemaname='public'"

            result = session.execute(tables_query).fetchall()
            table_names = {row[0] for row in result}

            expected_tables = {
                "forge_tasks",
                "forge_runs",
                "forge_langgraph_checkpoints",
                "forge_connector_runs"
            }

            assert expected_tables.issubset(table_names)


class TestTaskRepository:
    """Test task repository operations."""

    @pytest.mark.asyncio
    async def test_create_task(self, task_repository: TaskRepository):
        """Test creating a new task."""
        task_data = TaskCreate(
            task_id=f"test-task-{uuid.uuid4()}",
            description="Test task for integration test",
            required_capabilities=["planning", "building"],
            metadata={"test": "data"}
        )

        task = task_repository.create_or_update(task_data)

        assert task.task_id == task_data.task_id
        assert task.description == task_data.description
        assert task.required_capabilities == task_data.required_capabilities
        assert task.metadata_json == task_data.metadata
        assert task.status == TaskStatus.PENDING

    @pytest.mark.asyncio
    async def test_get_task(self, task_repository: TaskRepository):
        """Test retrieving a task."""
        # Create a task first
        task_id = f"test-get-task-{uuid.uuid4()}"
        task_data = TaskCreate(
            task_id=task_id,
            description="Test task for retrieval",
            required_capabilities=["planning"],
            metadata={"purpose": "test_get"}
        )

        created_task = task_repository.create_or_update(task_data)

        # Retrieve the task
        retrieved_task = task_repository.get(task_id)

        assert retrieved_task is not None
        assert retrieved_task.task_id == created_task.task_id
        assert retrieved_task.description == created_task.description

    @pytest.mark.asyncio
    async def test_list_tasks(self, task_repository: TaskRepository):
        """Test listing all tasks."""
        # Create multiple tasks
        task_ids = []
        for i in range(3):
            task_id = f"test-list-task-{i}-{uuid.uuid4()}"
            task_ids.append(task_id)
            task_data = TaskCreate(
                task_id=task_id,
                description=f"Test task {i}",
                required_capabilities=["planning"],
                metadata={"index": i}
            )
            task_repository.create_or_update(task_data)

        # List all tasks
        tasks = task_repository.list()

        # Check that our tasks are in the list
        retrieved_task_ids = {task.task_id for task in tasks}
        for task_id in task_ids:
            assert task_id in retrieved_task_ids

    @pytest.mark.asyncio
    async def test_update_task(self, task_repository: TaskRepository):
        """Test updating an existing task."""
        task_id = f"test-update-task-{uuid.uuid4()}"

        # Create initial task
        initial_data = TaskCreate(
            task_id=task_id,
            description="Initial description",
            required_capabilities=["planning"],
            metadata={"version": 1}
        )
        task_repository.create_or_update(initial_data)

        # Update the task
        updated_data = TaskCreate(
            task_id=task_id,
            description="Updated description",
            required_capabilities=["planning", "building"],
            metadata={"version": 2}
        )
        updated_task = task_repository.create_or_update(updated_data)

        assert updated_task.description == "Updated description"
        assert updated_task.required_capabilities == ["planning", "building"]
        assert updated_task.metadata_json == {"version": 2}


class TestDataIntegrity:
    """Test data integrity and constraints."""

    @pytest.mark.asyncio
    async def test_concurrent_operations(self, task_repository: TaskRepository):
        """Test database operations under concurrent access."""
        import asyncio

        async def create_task(index: int):
            task_data = TaskCreate(
                task_id=f"concurrent-task-{index}-{uuid.uuid4()}",
                description=f"Concurrent task {index}",
                required_capabilities=["planning"],
                metadata={"index": index}
            )
            return task_repository.create_or_update(task_data)

        # Create tasks concurrently
        tasks = await asyncio.gather(*[create_task(i) for i in range(5)])

        assert len(tasks) == 5
        for i, task in enumerate(tasks):
            assert f"Concurrent task {i}" in task.description
            assert task.metadata_json["index"] == i
