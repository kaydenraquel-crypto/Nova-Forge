"""LangGraph integration tests for Nova Forge."""

from __future__ import annotations

import pytest
from sqlmodel import SQLModel, create_engine

from backend.forge_orchestrator.forge_orchestrator.persistence.database import ForgeSessionManager
from backend.forge_orchestrator.forge_orchestrator.persistence.repositories import CheckpointRepository, TaskRepository
from backend.forge_orchestrator.forge_orchestrator.runtime import ForgeRuntime, LangGraphAdapter
from backend.forge_orchestrator.forge_orchestrator.schemas import ForgeRunRequest, Task, TaskCreate, TaskStatus
from backend.forge_orchestrator.forge_orchestrator.services import TaskService

pytest.importorskip("langgraph")


@pytest.fixture
def session_manager(tmp_path):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'langgraph_test.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    SQLModel.metadata.create_all(engine)
    return ForgeSessionManager(engine)


def test_langgraph_adapter_persists_and_resumes(session_manager):
    repository = CheckpointRepository(session_manager)
    task = Task(
        task_id="lg-checkpoint",
        description="Validate checkpoint persistence.",
        required_capabilities=["backend"],
    )
    adapter = LangGraphAdapter(repository)
    first_result = adapter.run(task)
    assert first_result.plan

    checkpoint = repository.latest_checkpoint(first_result.thread_id)
    assert checkpoint is not None
    assert checkpoint.get("plan")

    restarted_adapter = LangGraphAdapter(repository)
    resumed_result = restarted_adapter.run(task, thread_id=first_result.thread_id)
    assert any(
        "Resuming LangGraph execution" in entry for entry in resumed_result.log
    )
    assert resumed_result.thread_id == first_result.thread_id


def test_task_service_uses_langgraph_checkpoint(session_manager):
    checkpoint_repository = CheckpointRepository(session_manager)
    task_repository = TaskRepository(session_manager)

    adapter = LangGraphAdapter(checkpoint_repository)
    runtime = ForgeRuntime(enable_langgraph=True, langgraph_adapter=adapter)
    service = TaskService(repository=task_repository, runtime=runtime)

    create_payload = TaskCreate(
        task_id="lg-service",
        description="Exercise LangGraph-backed runtime.",
        required_capabilities=["backend"],
    )
    service.create_or_update_task(create_payload)

    first_run = service.trigger_run(ForgeRunRequest(task_id="lg-service"))
    assert first_run.status == TaskStatus.COMPLETED
    assert any("LangGraph audit report attached" in entry for entry in first_run.log)

    checkpoint = checkpoint_repository.latest_checkpoint("forge-thread-lg-service")
    assert checkpoint is not None

    restarted_adapter = LangGraphAdapter(checkpoint_repository)
    restarted_runtime = ForgeRuntime(enable_langgraph=True, langgraph_adapter=restarted_adapter)
    restarted_service = TaskService(repository=task_repository, runtime=restarted_runtime)

    second_run = restarted_service.trigger_run(ForgeRunRequest(task_id="lg-service"))
    assert any("Resuming LangGraph execution" in entry for entry in second_run.log)
    assert second_run.status == TaskStatus.COMPLETED

    task_record = task_repository.get_task("lg-service")
    assert task_record is not None
    triggers = task_record.metadata.get("connector_triggers", {})
    assert "review" in triggers and "codex" in triggers["review"]
