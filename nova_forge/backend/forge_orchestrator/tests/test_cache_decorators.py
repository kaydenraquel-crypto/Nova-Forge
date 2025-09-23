"""Tests for Redis-backed cache decorators."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from unittest.mock import Mock

from backend.forge_orchestrator.cache.cache_decorators import invalidate_cache, redis_cache


class FakeRedis:
    def __init__(self) -> None:
        self.storage: dict[str, bytes] = {}

    def get(self, key: str) -> bytes | None:
        return self.storage.get(key)

    def set(self, key: str, value: bytes) -> None:
        self.storage[key] = value

    def setex(self, key: str, ttl: int, value: bytes) -> None:
        self.storage[key] = value

    def delete(self, key: str) -> None:
        self.storage.pop(key, None)


def test_redis_cache_memoises_results() -> None:
    fake_client = FakeRedis()
    manager = Mock()
    manager.try_get_client.return_value = fake_client

    calls = {"count": 0}

    @redis_cache(manager, namespace="demo")
    def expensive(x: int) -> int:
        calls["count"] += 1
        return x * 2

    assert expensive(2) == 4
    assert expensive(2) == 4
    assert calls["count"] == 1


def test_invalidate_cache_removes_entry() -> None:
    fake_client = FakeRedis()
    manager = Mock()
    manager.try_get_client.return_value = fake_client

    @redis_cache(manager, namespace="demo")
    def double(x: int) -> int:
        return x * 2

    assert double(3) == 6
    key = next(iter(fake_client.storage))
    invalidate_cache(manager, namespace="demo", key=key.split(":", 1)[1])
    assert fake_client.storage == {}
