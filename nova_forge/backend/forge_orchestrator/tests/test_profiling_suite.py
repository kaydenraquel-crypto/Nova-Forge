"""Tests for the PERF-001 profiling toolkit."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from backend.forge_orchestrator.profiling import (
    BottleneckDetector,
    CacheAdapter,
    CacheAnalyzer,
    CacheStats,
    MemoryAnalyzer,
    ProfilerSuite,
    ProfilingSnapshot,
)


def test_profiler_suite_records_snapshot() -> None:
    suite = ProfilerSuite()
    suite.profile_block("example", lambda: sum(range(10_000)))
    snapshot = suite.latest_snapshot("example")
    assert snapshot is not None
    assert snapshot.duration_ms is not None
    assert snapshot.extra["total_calls"] >= 1


@pytest.mark.asyncio
async def test_profiler_suite_async_profile() -> None:
    suite = ProfilerSuite()

    async def _workload(delay: float) -> str:
        await asyncio.sleep(delay)
        return "done"

    result = await suite.profile_async_block("async", _workload, 0.01)
    assert result == "done"
    snapshot = suite.latest_snapshot("async")
    assert snapshot is not None
    assert snapshot.duration_ms is not None


def test_memory_analyzer_detects_regression(monkeypatch: pytest.MonkeyPatch) -> None:
    analyzer = MemoryAnalyzer(history_size=5)

    class _FakeProcess:
        def __init__(self) -> None:
            self._values = [50 * 1024 * 1024, 80 * 1024 * 1024]

        def memory_info(self):
            class _Info:
                def __init__(self, rss: int) -> None:
                    self.rss = rss

            return _Info(self._values.pop(0))

    analyzer._process = _FakeProcess()  # type: ignore[attr-defined]
    analyzer.sample()
    analyzer.sample()
    regression = analyzer.detect_regression(tolerance_percent=10)
    assert regression is not None
    assert regression["increase_percent"] >= 10


def test_bottleneck_detector_flags_cpu() -> None:
    detector = BottleneckDetector(cpu_warning=70.0, cpu_critical=90.0)
    snapshot = ProfilingSnapshot(
        name="cpu",
        started_at=datetime.now(timezone.utc),
        ended_at=datetime.now(timezone.utc),
        duration_ms=120.0,
        cpu_percent=95.0,
        memory_mb=128.0,
        extra={"top_functions": []},
    )
    detector.ingest_snapshot(snapshot)
    report = detector.analyze()
    assert report.regression_detected is True
    assert any(finding.category == "cpu" for finding in report.findings)



def test_cache_analyzer_compare_detects_drop() -> None:
    analyzer = CacheAnalyzer()

    class _StaticAdapter(CacheAdapter):
        def __init__(self, stats: CacheStats) -> None:
            self._stats = stats

        def fetch_stats(self) -> CacheStats:
            return self._stats

    baseline = CacheStats(
        backend="redis",
        window_seconds=60,
        hits=90,
        misses=10,
        evictions=0,
        timestamp=datetime.now(timezone.utc),
    )

    current = CacheStats(
        backend="redis",
        window_seconds=60,
        hits=50,
        misses=50,
        evictions=5,
        timestamp=datetime.now(timezone.utc),
    )

    analyzer.register_adapter("redis", _StaticAdapter(current))
    analyzer.capture_stats("redis")

    result = analyzer.compare("redis", baseline, tolerance=0.05)
    assert result is not None
    assert result["severity"] in {"warning", "critical"}


