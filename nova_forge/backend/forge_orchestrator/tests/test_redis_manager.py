"""Tests for Redis connection manager."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from unittest.mock import Mock, patch

import pytest
from redis.exceptions import ConnectionError as RedisConnectionErrorRaw

from backend.forge_orchestrator.cache.redis_client import (
    RedisClientConfig,
    RedisConnectionError,
    RedisManager,
    SentinelEndpoint,
)


def test_manager_uses_url_and_pings() -> None:
    mock_client = Mock()
    mock_client.ping.return_value = True
    with patch("backend.forge_orchestrator.cache.redis_client.Redis.from_url", return_value=mock_client):
        manager = RedisManager(RedisClientConfig(url="redis://localhost:6379/0"))
        client = manager.get_client()
    assert client is mock_client
    mock_client.ping.assert_called_once()


def test_manager_handles_sentinel() -> None:
    mock_client = Mock()
    mock_client.ping.return_value = True
    sentinel_mock = Mock()
    sentinel_mock.master_for.return_value = mock_client
    with patch("backend.forge_orchestrator.cache.redis_client.Sentinel", return_value=sentinel_mock):
        manager = RedisManager(
            RedisClientConfig(
                sentinel_endpoints=(SentinelEndpoint(host="redis-sentinel", port=26379),),
                sentinel_service="mymaster",
            )
        )
        client = manager.get_client()
    assert client is mock_client
    sentinel_mock.master_for.assert_called_once_with(
        "mymaster",
        db=0,
        password=None,
        ssl=False,
        socket_timeout=5.0,
        decode_responses=True,
    )


def test_manager_retries_and_raises() -> None:
    with patch(
        "backend.forge_orchestrator.cache.redis_client.Redis.from_url",
        side_effect=RedisConnectionErrorRaw("boom"),
    ):
        manager = RedisManager(RedisClientConfig(url="redis://localhost:6379/0", retry_attempts=2))
        with pytest.raises(RedisConnectionError):
            manager.get_client()


def test_try_get_client_returns_none_on_failure() -> None:
    with patch(
        "backend.forge_orchestrator.cache.redis_client.Redis.from_url",
        side_effect=RedisConnectionErrorRaw("boom"),
    ):
        manager = RedisManager(RedisClientConfig(url="redis://localhost:6379/0", retry_attempts=1))
        assert manager.try_get_client() is None
