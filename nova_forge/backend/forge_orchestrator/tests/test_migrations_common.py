"""Tests for migration helper utilities."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

os.environ.setdefault("FORGE_USE_SIMULATED_CONNECTORS", "true")
import pytest

from backend.forge_orchestrator.migrations import common
from backend.forge_orchestrator.forge_orchestrator.persistence.models import TaskModel


def test_resolve_tables_default_returns_all() -> None:
    tables = common.resolve_tables(None)
    assert tables
    assert {table.name for table in tables} == set(common.TABLES)


def test_resolve_tables_invalid_name() -> None:
    with pytest.raises(ValueError):
        common.resolve_tables(["not_a_table"])


def test_progress_tracker_render_progress() -> None:
    tracker = common.ProgressTracker(total=10)
    tracker.advance(5)
    text = tracker.render()
    assert "5/10" in text
    assert "%" in text


def test_normalize_record_handles_sqlmodel_serialisation() -> None:
    model = TaskModel(task_id="T-1", description="demo", required_capabilities=[], metadata_json={})
    data = common.normalize_record(model)
    assert data["task_id"] == "T-1"
    assert data["description"] == "demo"
