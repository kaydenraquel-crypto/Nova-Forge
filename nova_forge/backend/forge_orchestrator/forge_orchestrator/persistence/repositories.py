"""Repository abstractions for Nova Forge persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple
from uuid import uuid4

from sqlmodel import select

from connectors.protocols import ConnectorResult

from ..schemas import ConnectorRunRecord, ForgeRun, Task, TaskCreate, TaskStatus
from .database import ForgeSessionManager
from .models import ConnectorRunModel, ForgeRunModel, LangGraphCheckpointModel, TaskModel


class TaskRepository:
    """Encapsulates CRUD operations for tasks, runs, and connector executions."""

    def __init__(self, session_manager: ForgeSessionManager) -> None:
        self._session_manager = session_manager

    def upsert_task(self, payload: TaskCreate) -> Tuple[Task, bool]:
        created = False
        with self._session_manager.session() as session:
            model = session.get(TaskModel, payload.task_id)
            if model:
                model.description = payload.description
                model.required_capabilities = payload.required_capabilities
                model.metadata_json = payload.metadata
                model.updated_at = datetime.now(UTC)
            else:
                created = True
                model = TaskModel(
                    task_id=payload.task_id,
                    description=payload.description,
                    required_capabilities=payload.required_capabilities,
                    metadata_json=payload.metadata,
                )
                session.add(model)
            session.flush()
            session.refresh(model)
            return self._to_task_schema(model), created

    def update_connector_triggers(self, task_id: str, connectors: Iterable[str]) -> Task:
        connector_list = list(dict.fromkeys(connector.lower() for connector in connectors if connector))
        if not connector_list:
            task = self.get_task(task_id)
            if task is None:
                raise KeyError(task_id)
            return task
        with self._session_manager.session() as session:
            model = session.get(TaskModel, task_id)
            if not model:
                raise KeyError(task_id)
            metadata = dict(model.metadata_json or {})
            triggers = metadata.get("connector_triggers", {})
            if not isinstance(triggers, dict):
                triggers = {}
            triggers = {stage: list(values) for stage, values in triggers.items() if isinstance(values, list)}
            for connector in connector_list:
                stage = "audit" if connector == "gemini" else "review"
                stage_list = triggers.setdefault(stage, [])
                if connector not in stage_list:
                    stage_list.append(connector)
            metadata["connector_triggers"] = triggers
            model.metadata_json = metadata
            model.updated_at = datetime.now(UTC)
            session.flush()
            session.refresh(model)
            return self._to_task_schema(model)

    def list_tasks(self) -> List[Task]:
        with self._session_manager.session() as session:
            results = session.exec(select(TaskModel)).all()
            return [self._to_task_schema(model) for model in results]

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._session_manager.session() as session:
            model = session.get(TaskModel, task_id)
            if not model:
                return None
            return self._to_task_schema(model)

    def ensure_task(self, task_id: str, description: Optional[str] = None) -> Task:
        with self._session_manager.session() as session:
            model = session.get(TaskModel, task_id)
            if not model:
                model = TaskModel(
                    task_id=task_id,
                    description=description or "Ad-hoc task",
                    required_capabilities=[],
                    metadata_json={},
                )
                session.add(model)
                session.flush()
                session.refresh(model)
            return self._to_task_schema(model)

    def record_run(
        self,
        task_id: str,
        plan: str,
        build_summary: str,
        log: Iterable[str],
        status: TaskStatus,
        thread_id: Optional[str],
    ) -> ForgeRun:
        with self._session_manager.session() as session:
            task_model = session.get(TaskModel, task_id)
            if not task_model:
                task_model = TaskModel(
                    task_id=task_id,
                    description="Ad-hoc task",
                    required_capabilities=[],
                    metadata_json={},
                )
                session.add(task_model)
                session.flush()
            run_id = f"run-{uuid4()}"
            run_model = ForgeRunModel(
                run_id=run_id,
                task_id=task_id,
                plan=plan,
                build_summary=build_summary,
                log=list(log),
                status=status.value,
                thread_id=thread_id,
            )
            session.add(run_model)
            task_model.last_run_id = run_id
            task_model.status = status.value
            task_model.updated_at = datetime.now(UTC)
            session.flush()
            session.refresh(run_model)
            return self._to_run_schema(run_model)

    def record_connector_run(
        self,
        task_id: str,
        connector_name: str,
        stage: str,
        action: str,
        result: ConnectorResult,
        objective: str,
    ) -> ConnectorRunRecord:
        with self._session_manager.session() as session:
            record = ConnectorRunModel(
                task_id=task_id,
                connector_name=connector_name,
                stage=stage,
                action=action,
                request_id=result.request_id,
                status=result.status.value,
                summary=result.summary,
                objective=objective,
                artifacts=[artifact.model_dump() for artifact in result.artifacts],
                log=list(result.log),
            )
            session.add(record)
            session.flush()
            session.refresh(record)
            return self._to_connector_run_schema(record)

    def list_connector_runs(self, connector_name: str) -> List[ConnectorRunRecord]:
        with self._session_manager.session() as session:
            statement = (
                select(ConnectorRunModel)
                .where(ConnectorRunModel.connector_name == connector_name)
                .order_by(ConnectorRunModel.created_at.desc())
            )
            results = session.exec(statement).all()
            return [self._to_connector_run_schema(model) for model in results]

    def latest_run(self, task_id: str) -> Optional[ForgeRun]:
        with self._session_manager.session() as session:
            statement = (
                select(ForgeRunModel)
                .where(ForgeRunModel.task_id == task_id)
                .order_by(ForgeRunModel.created_at.desc())
                .limit(1)
            )
            run_model = session.exec(statement).first()
            if not run_model:
                return None
            return self._to_run_schema(run_model)

    @staticmethod
    def _to_task_schema(model: TaskModel) -> Task:
        return Task(
            task_id=model.task_id,
            description=model.description,
            required_capabilities=model.required_capabilities,
            metadata=model.metadata_json,
            status=TaskStatus(model.status),
            last_run_id=model.last_run_id,
        )

    @staticmethod
    def _to_run_schema(model: ForgeRunModel) -> ForgeRun:
        return ForgeRun(
            run_id=model.run_id,
            task_id=model.task_id,
            plan=model.plan,
            build_summary=model.build_summary,
            log=model.log,
            status=TaskStatus(model.status),
        )

    @staticmethod
    def _to_connector_run_schema(model: ConnectorRunModel) -> ConnectorRunRecord:
        return ConnectorRunRecord(
            id=model.id,
            task_id=model.task_id,
            connector_name=model.connector_name,
            stage=model.stage,
            action=model.action,
            request_id=model.request_id,
            status=model.status,
            summary=model.summary,
            objective=model.objective,
            artifacts=model.artifacts,
            log=model.log,
            created_at=model.created_at,
        )


class CheckpointRepository:
    """Stores and retrieves LangGraph checkpoint state."""

    def __init__(self, session_manager: ForgeSessionManager) -> None:
        self._session_manager = session_manager

    def save_checkpoint(self, thread_id: str, state: Dict[str, Any]) -> None:
        with self._session_manager.session() as session:
            record = LangGraphCheckpointModel(thread_id=thread_id, state=state)
            session.add(record)

    def latest_checkpoint(self, thread_id: str) -> Optional[Dict[str, Any]]:
        with self._session_manager.session() as session:
            statement = (
                select(LangGraphCheckpointModel)
                .where(LangGraphCheckpointModel.thread_id == thread_id)
                .order_by(LangGraphCheckpointModel.created_at.desc())
                .limit(1)
            )
            result = session.exec(statement).first()
            if not result:
                return None
            return result.state