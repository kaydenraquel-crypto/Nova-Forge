"""Cache performance analysis utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional

try:
    from redis import Redis
except ImportError:  # pragma: no cover - optional dependency
    Redis = Any  # type: ignore

from ..cache.redis_client import RedisManager


@dataclass
class CacheStats:
    """Summary statistics for a cache backend."""

    backend: str
    window_seconds: int
    hits: int
    misses: int
    evictions: int = 0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def hit_ratio(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 0.0


class CacheAdapter:
    """Adapter interface for cache backends."""

    def fetch_stats(self) -> CacheStats:
        raise NotImplementedError


class RedisCacheAdapter(CacheAdapter):
    """Adapter that gathers statistics from a Redis instance."""

    def __init__(self, manager: RedisManager, *, window_seconds: int = 60) -> None:
        self._manager = manager
        self._window_seconds = window_seconds
        self._last_hits: Optional[int] = None
        self._last_misses: Optional[int] = None
        self._last_evictions: Optional[int] = None

    def fetch_stats(self) -> CacheStats:
        client = self._manager.try_get_client()
        if client is None:
            return CacheStats(
                backend="redis",
                window_seconds=self._window_seconds,
                hits=0,
                misses=0,
                evictions=0,
                extra={"status": "unavailable"},
            )

        info = client.info(section="stats")
        total_hits = int(info.get("keyspace_hits", 0))
        total_misses = int(info.get("keyspace_misses", 0))
        total_evictions = int(info.get("evicted_keys", 0))

        hits = max(total_hits - (self._last_hits or 0), 0)
        misses = max(total_misses - (self._last_misses or 0), 0)
        evictions = max(total_evictions - (self._last_evictions or 0), 0)

        self._last_hits = total_hits
        self._last_misses = total_misses
        self._last_evictions = total_evictions

        return CacheStats(
            backend="redis",
            window_seconds=self._window_seconds,
            hits=hits,
            misses=misses,
            evictions=evictions,
            extra={
                "total_hits": total_hits,
                "total_misses": total_misses,
                "total_evictions": total_evictions,
            },
        )


class CacheAnalyzer:
    """Coordinates cache adapters and detects hit ratio regressions."""

    def __init__(self) -> None:
        self._adapters: Dict[str, CacheAdapter] = {}
        self._history: Dict[str, CacheStats] = {}

    def register_adapter(self, name: str, adapter: CacheAdapter) -> None:
        """Register a cache adapter by name."""
        if name in self._adapters:
            raise ValueError(f"Adapter '{name}' already registered")
        self._adapters[name] = adapter

    def capture_stats(self, name: str) -> CacheStats:
        """Capture current stats for the specified cache."""
        adapter = self._adapters.get(name)
        if adapter is None:
            raise KeyError(f"Adapter '{name}' is not registered")
        stats = adapter.fetch_stats()
        self._history[name] = stats
        return stats

    def compare(self, name: str, baseline: CacheStats, tolerance: float = 0.1) -> Optional[Dict[str, Any]]:
        """Compare current stats against a baseline.

        Args:
            name: Registered cache name.
            baseline: Baseline statistics to compare with.
            tolerance: Allowed drop in hit ratio (expressed as decimal).
        """
        current = self._history.get(name)
        if current is None:
            return None

        delta_ratio = baseline.hit_ratio - current.hit_ratio
        if delta_ratio <= tolerance:
            return None

        severity = "warning" if delta_ratio <= tolerance * 2 else "critical"
        recommendation = [
            "Review cache key selection and consider warming frequently accessed keys",
            "Validate eviction policies and memory limits",
        ]
        if current.evictions > baseline.evictions:
            recommendation.append("Cache evictions increased; consider raising capacity or adjusting TTL")

        return {
            "severity": severity,
            "baseline_hit_ratio": round(baseline.hit_ratio, 3),
            "current_hit_ratio": round(current.hit_ratio, 3),
            "delta_ratio": round(delta_ratio, 3),
            "recommendations": recommendation,
        }

    def iter_history(self) -> Iterable[CacheStats]:
        """Iterate over cached stats."""
        return tuple(self._history.values())

    def reset(self) -> None:
        """Clear stored history and adapters."""
        self._history.clear()
        self._adapters.clear()
