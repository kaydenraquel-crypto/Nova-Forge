"""Nova Forge orchestration package."""

from __future__ import annotations

import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.append(str(_REPO_ROOT))

__all__ = ["app", "get_app"]


def _load_app() -> ModuleType:
    return import_module("backend.forge_orchestrator.forge_orchestrator.app")


def get_app() -> Any:
    """Return the FastAPI application instance without importing on module load."""

    module = _load_app()
    return module.app


def __getattr__(name: str) -> Any:  # pragma: no cover - module level delegation
    if name == "app":
        return get_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
