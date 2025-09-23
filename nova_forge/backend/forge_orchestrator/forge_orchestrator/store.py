"""State management for Nova Forge Phase 0."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Dict, List, Optional
from uuid import uuid4

from .schemas import ForgeRun, Task, TaskCreate, TaskStatus


class InMemoryTaskStore:
    """Simple in-memory store suitable for Phase 0 development."""

    def __init__(self) -> None:
        self._tasks: Dict[str, Task] = {}
        self._runs: Dict[str, ForgeRun] = {}
        self._task_runs: Dict[str, List[str]] = {}

    def upsert_task(self, payload: TaskCreate) -> Task:
        task = Task(**payload.model_dump())
        existing = self._tasks.get(task.task_id)
        if existing:
            # Preserve existing status and last run if task already exists.
            task.status = existing.status
            task.last_run_id = existing.last_run_id
        self._tasks[task.task_id] = task
        return task

    def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    def list_tasks(self) -> List[Task]:
        return list(self._tasks.values())

    def record_run(
        self,
        task_id: str,
        plan: str,
        build_summary: str,
        log: List[str],
        status: TaskStatus,
    ) -> ForgeRun:
        run_id = f"run-{uuid4()}"
        entry = ForgeRun(
            run_id=run_id,
            task_id=task_id,
            plan=plan,
            build_summary=build_summary,
            log=[f"[{datetime.now(UTC).isoformat()}Z] {line}" for line in log],
            status=status,
        )
        self._runs[run_id] = entry
        self._task_runs.setdefault(task_id, []).append(run_id)
        task = self._tasks.get(task_id)
        if task:
            task.last_run_id = run_id
            task.status = status
            self._tasks[task_id] = task
        return entry

    def latest_run(self, task_id: str) -> Optional[ForgeRun]:
        run_ids = self._task_runs.get(task_id)
        if not run_ids:
            return None
        return self._runs[run_ids[-1]]
