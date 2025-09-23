"""Memory analysis utilities for Nova Forge profiling."""

from __future__ import annotations

import statistics
import tracemalloc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

import psutil

_MB = 1024 * 1024


@dataclass
class MemorySample:
    """Point-in-time memory statistics."""

    timestamp: datetime
    rss_mb: float
    peak_mb: Optional[float] = None
    allocations: Optional[List[Dict[str, Any]]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class MemoryAnalyzer:
    """Tracks process memory usage and detects regressions."""

    def __init__(self, history_size: int = 20, capture_allocations: int = 5) -> None:
        self.history_size = max(2, history_size)
        self.capture_allocations = max(0, capture_allocations)
        self._history: List[MemorySample] = []
        self._process = psutil.Process()

    def sample(self, include_traces: bool = False) -> MemorySample:
        """Capture a new memory sample."""
        timestamp = datetime.now(timezone.utc)
        rss_mb = self._process.memory_info().rss / _MB
        peak_mb: Optional[float] = None
        allocations: Optional[List[Dict[str, Any]]] = None
        metadata: Dict[str, Any] = {}

        if include_traces:
            if not tracemalloc.is_tracing():
                tracemalloc.start()
            current, peak = tracemalloc.get_traced_memory()
            peak_mb = peak / _MB
            metadata["tracked_bytes"] = current
            if self.capture_allocations:
                snapshot = tracemalloc.take_snapshot()
                top_stats = snapshot.statistics("lineno")[: self.capture_allocations]
                allocations = [
                    {
                        "file": str(stat.traceback[0].filename),
                        "line": stat.traceback[0].lineno,
                        "size_kb": round(stat.size / 1024, 2),
                        "count": stat.count,
                    }
                    for stat in top_stats
                ]

        sample = MemorySample(
            timestamp=timestamp,
            rss_mb=round(rss_mb, 3),
            peak_mb=round(peak_mb, 3) if peak_mb is not None else None,
            allocations=allocations,
            metadata=metadata,
        )

        self._history.append(sample)
        if len(self._history) > self.history_size:
            self._history.pop(0)
        return sample

    def history(self) -> Iterable[MemorySample]:
        """Return previously recorded samples."""
        return tuple(self._history)

    def detect_regression(self, tolerance_percent: float = 10.0) -> Optional[Dict[str, Any]]:
        """Detect memory usage regressions beyond the tolerance."""
        if len(self._history) < 2:
            return None

        latest = self._history[-1]
        baseline_values = [sample.rss_mb for sample in self._history[:-1]]
        baseline = statistics.fmean(baseline_values)
        if baseline <= 0:
            return None

        increase = latest.rss_mb - baseline
        increase_percent = (increase / baseline) * 100

        if increase_percent < tolerance_percent:
            return None

        regression = {
            "baseline_mb": round(baseline, 3),
            "current_mb": round(latest.rss_mb, 3),
            "increase_percent": round(increase_percent, 2),
            "timestamp": latest.timestamp.isoformat(),
        }

        if latest.peak_mb:
            regression["peak_mb"] = latest.peak_mb

        return regression

    def reset(self) -> None:
        """Clear stored history."""
        self._history.clear()
