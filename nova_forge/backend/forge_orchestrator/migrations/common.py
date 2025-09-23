"""Shared helpers for Nova Forge database migration scripts."""

from __future__ import annotations

import json
import math
import os
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence

from sqlalchemy import func
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine, select

from forge_orchestrator.persistence import models as orm_models


@dataclass(frozen=True)
class TableConfig:
    """Metadata describing how to export and import a SQLModel table."""

    name: str
    model: type[SQLModel]
    primary_key: str
    order_by: Sequence[str]

    def pk_value(self, record: Mapping[str, Any]) -> Any:
        return record[self.primary_key]

    def order_columns(self) -> Sequence[Any]:
        return [getattr(self.model, column) for column in self.order_by]


TABLES: Dict[str, TableConfig] = {
    "forge_tasks": TableConfig(
        name="forge_tasks",
        model=orm_models.TaskModel,
        primary_key="task_id",
        order_by=("task_id",),
    ),
    "forge_runs": TableConfig(
        name="forge_runs",
        model=orm_models.ForgeRunModel,
        primary_key="run_id",
        order_by=("run_id",),
    ),
    "forge_langgraph_checkpoints": TableConfig(
        name="forge_langgraph_checkpoints",
        model=orm_models.LangGraphCheckpointModel,
        primary_key="id",
        order_by=("id",),
    ),
    "forge_connector_runs": TableConfig(
        name="forge_connector_runs",
        model=orm_models.ConnectorRunModel,
        primary_key="id",
        order_by=("id",),
    ),
}


def resolve_tables(selected: Optional[Sequence[str]]) -> List[TableConfig]:
    """Return configured table metadata; validate requested names."""

    if not selected:
        return list(TABLES.values())
    missing = [name for name in selected if name not in TABLES]
    if missing:
        raise ValueError(f"Unknown table(s) requested: {', '.join(missing)}")
    return [TABLES[name] for name in selected]


def create_sqlalchemy_engine(url: str, echo: bool = False) -> Engine:
    """Create an engine that works for both SQLite and PostgreSQL URLs."""

    connect_args: Dict[str, Any] = {}
    if url.startswith("sqlite"):  # allow multi-threaded access
        connect_args["check_same_thread"] = False
    return create_engine(url, echo=echo, connect_args=connect_args)


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class ProgressTracker:
    """Simple progress/ETA reporter for CLI scripts."""

    def __init__(self, total: int, start_offset: int = 0) -> None:
        self.total = max(total, 0)
        self.start_time = time.monotonic()
        self.completed = start_offset

    def advance(self, delta: int) -> None:
        self.completed += delta

    def render(self, prefix: str = "") -> str:
        if self.total <= 0:
            percent = 100.0
        else:
            percent = (self.completed / self.total) * 100
        elapsed = time.monotonic() - self.start_time
        rate = self.completed / elapsed if elapsed > 0 else 0
        remaining = (self.total - self.completed) / rate if rate > 0 else math.inf
        eta = _format_duration(remaining)
        elapsed_text = _format_duration(elapsed)
        return f"{prefix}{self.completed}/{self.total} ({percent:0.1f}%) elapsed={elapsed_text} eta={eta}"


def _format_duration(seconds: float) -> str:
    if seconds == math.inf:
        return "--"
    minutes, sec = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:d}h{minutes:02d}m{sec:02d}s"
    if minutes:
        return f"{minutes:d}m{sec:02d}s"
    return f"{sec:d}s"


def count_rows(session: Session, table: TableConfig) -> int:
    statement = select(func.count()).select_from(table.model)
    return session.exec(statement).one()


def iter_table_rows(
    session: Session,
    table: TableConfig,
    *,
    batch_size: int = 500,
    offset: int = 0,
) -> Iterator[SQLModel]:
    order_columns = table.order_columns()
    fetched = offset
    while True:
        statement = select(table.model).order_by(*order_columns).offset(fetched).limit(batch_size)
        rows = session.exec(statement).all()
        if not rows:
            break
        for row in rows:
            yield row
        fetched += len(rows)


def ensure_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path: Path, payload: Any) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
    tmp_path.replace(path)


def console(message: str) -> None:
    print(message, file=sys.stderr)


def normalize_record(model: SQLModel) -> Dict[str, Any]:
    """Convert SQLModel instance into JSON-serialisable dict with stable ordering."""

    record = model.model_dump(mode="json")
    return record


def read_existing_lines(path: Path) -> List[str]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle]


def skip_lines(iterator: Iterable[str], to_skip: int) -> Iterator[str]:
    skipped = 0
    for line in iterator:
        if skipped < to_skip:
            skipped += 1
            continue
        yield line


