"""Core profiling orchestration utilities."""

from __future__ import annotations

import cProfile
import inspect
import io
import logging
import pstats
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, Optional, Protocol

import psutil

logger = logging.getLogger(__name__)
_MB = 1024 * 1024


class ProfilableCallable(Protocol):
    """Protocol for callables that can be profiled."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - protocol definition
        ...


@dataclass
class ProfilingSnapshot:
    """Aggregated profiling data for a single run."""

    name: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    cpu_percent: Optional[float] = None
    memory_mb: Optional[float] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        """Return a JSON serialisable representation."""
        payload = {
            "name": self.name,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration_ms": self.duration_ms,
            "cpu_percent": self.cpu_percent,
            "memory_mb": self.memory_mb,
            "extra": self.extra,
        }
        return payload


class ProfilerSuite:
    """High-level entry point that coordinates CPU and async profiling."""

    def __init__(
        self,
        *,
        metrics_recorder: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        top_calls: int = 10,
    ) -> None:
        self._process = psutil.Process()
        self._snapshots: Dict[str, ProfilingSnapshot] = {}
        self._metrics_recorder = metrics_recorder
        self._top_calls = top_calls

    def profile_block(self, name: str, func: ProfilableCallable, *args: Any, **kwargs: Any) -> Any:
        """Profile a synchronous callable and capture a snapshot."""
        profiler = cProfile.Profile()
        snapshot = ProfilingSnapshot(name=name, started_at=datetime.now(timezone.utc))
        self._process.cpu_percent(interval=None)  # Prime CPU measurement window
        start_memory = self._process.memory_info().rss / _MB
        profiler.enable()
        error: Optional[BaseException] = None
        result: Any = None
        try:
            result = func(*args, **kwargs)
            return result
        except BaseException as exc:  # pragma: no cover - passthrough for caller visibility
            error = exc
            raise
        finally:
            profiler.disable()
            end_time = datetime.now(timezone.utc)
            duration_ms = (end_time - snapshot.started_at).total_seconds() * 1000.0
            current_memory = self._process.memory_info().rss / _MB
            cpu_percent = self._process.cpu_percent(interval=None)
            snapshot.ended_at = end_time
            snapshot.duration_ms = duration_ms
            snapshot.cpu_percent = round(cpu_percent, 2)
            snapshot.memory_mb = round(max(start_memory, current_memory), 3)
            snapshot.extra = self._build_extra(profiler, error)
            self._snapshots[name] = snapshot
            self._emit_metrics(snapshot)

    async def profile_async_block(self, name: str, func: ProfilableCallable, *args: Any, **kwargs: Any) -> Any:
        """Profile an asynchronous callable."""
        profiler = cProfile.Profile()
        snapshot = ProfilingSnapshot(name=name, started_at=datetime.now(timezone.utc))
        self._process.cpu_percent(interval=None)
        start_memory = self._process.memory_info().rss / _MB
        profiler.enable()
        error: Optional[BaseException] = None
        result: Any = None
        try:
            maybe_coro = func(*args, **kwargs)
            if inspect.isawaitable(maybe_coro):
                result = await maybe_coro
            else:
                result = maybe_coro
            return result
        except BaseException as exc:  # pragma: no cover - passthrough for caller visibility
            error = exc
            raise
        finally:
            profiler.disable()
            end_time = datetime.now(timezone.utc)
            duration_ms = (end_time - snapshot.started_at).total_seconds() * 1000.0
            current_memory = self._process.memory_info().rss / _MB
            cpu_percent = self._process.cpu_percent(interval=None)
            snapshot.ended_at = end_time
            snapshot.duration_ms = duration_ms
            snapshot.cpu_percent = round(cpu_percent, 2)
            snapshot.memory_mb = round(max(start_memory, current_memory), 3)
            snapshot.extra = self._build_extra(profiler, error)
            self._snapshots[name] = snapshot
            self._emit_metrics(snapshot)

    def latest_snapshot(self, name: str) -> Optional[ProfilingSnapshot]:
        """Return the latest snapshot captured for the given name."""
        return self._snapshots.get(name)

    def iter_snapshots(self) -> Iterable[ProfilingSnapshot]:
        """Iterate over captured snapshots."""
        return tuple(self._snapshots.values())

    def reset(self) -> None:
        """Clear cached snapshots."""
        self._snapshots.clear()

    def _build_extra(self, profiler: cProfile.Profile, error: Optional[BaseException]) -> Dict[str, Any]:
        stats_stream = io.StringIO()
        stats = pstats.Stats(profiler, stream=stats_stream)
        stats.strip_dirs()
        stats.sort_stats("cumtime")
        stats.print_stats(self._top_calls)
        top_entries = []
        for func, (cc, nc, tt, ct, callers) in stats.stats.items():
            filename, line_no, func_name = func
            top_entries.append(
                {
                    "function": f"{filename}:{line_no}:{func_name}",
                    "call_count": cc,
                    "cumulative_time_ms": round(ct * 1000, 3),
                    "self_time_ms": round(tt * 1000, 3),
                    "time_per_call_ms": round((tt / cc) * 1000, 3) if cc else 0.0,
                }
            )
        top_entries.sort(key=lambda item: item["cumulative_time_ms"], reverse=True)
        top_entries = top_entries[: self._top_calls]
        payload: Dict[str, Any] = {
            "total_calls": stats.total_calls,
            "top_functions": top_entries,
            "profile_print": stats_stream.getvalue(),
        }
        if error is not None:
            payload["error"] = repr(error)
        return payload

    def _emit_metrics(self, snapshot: ProfilingSnapshot) -> None:
        if not self._metrics_recorder:
            return
        payload = {
            "duration_ms": snapshot.duration_ms or 0.0,
            "cpu_percent": snapshot.cpu_percent or 0.0,
            "memory_mb": snapshot.memory_mb or 0.0,
        }
        try:
            self._metrics_recorder("performance.profile", payload)
        except Exception:  # pragma: no cover - metrics should not break profiling
            logger.debug("Failed to record metrics", exc_info=True)
