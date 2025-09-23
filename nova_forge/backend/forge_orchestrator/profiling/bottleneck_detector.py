"""Correlation engine that ranks performance bottlenecks."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from .cache_analyzer import CacheStats
from .memory_analyzer import MemorySample
from .profiler import ProfilingSnapshot
from .query_optimizer import QueryInsight


@dataclass
class BottleneckFinding:
    """Single bottleneck insight."""

    category: str
    description: str
    severity: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BottleneckReport:
    """Aggregated report over multiple signals."""

    generated_at: datetime
    findings: List[BottleneckFinding] = field(default_factory=list)
    regression_detected: bool = False
    summary: Optional[str] = None


class BottleneckDetector:
    """Combines profiler, memory, query, and cache signals."""

    def __init__(self, *, cpu_critical: float = 95.0, cpu_warning: float = 85.0, cache_warning: float = 0.8) -> None:
        self._snapshots: List[ProfilingSnapshot] = []
        self._memory_samples: List[MemorySample] = []
        self._query_insights: List[QueryInsight] = []
        self._cache_stats: List[CacheStats] = []
        self._cpu_critical = cpu_critical
        self._cpu_warning = cpu_warning
        self._cache_warning = cache_warning

    def ingest_snapshot(self, snapshot: ProfilingSnapshot) -> None:
        self._snapshots.append(snapshot)

    def ingest_memory(self, sample: MemorySample) -> None:
        self._memory_samples.append(sample)

    def ingest_queries(self, insights: Iterable[QueryInsight]) -> None:
        self._query_insights.extend(insights)

    def ingest_cache(self, stats: CacheStats) -> None:
        self._cache_stats.append(stats)

    def analyze(self) -> BottleneckReport:
        """Generate a consolidated bottleneck report."""
        findings: List[BottleneckFinding] = []
        regression = False

        latest_snapshot = self._latest_snapshot()
        if latest_snapshot and latest_snapshot.cpu_percent is not None:
            severity = None
            if latest_snapshot.cpu_percent >= self._cpu_critical:
                severity = "critical"
            elif latest_snapshot.cpu_percent >= self._cpu_warning:
                severity = "warning"
            if severity:
                findings.append(
                    BottleneckFinding(
                        category="cpu",
                        severity=severity,
                        description=f"CPU usage at {latest_snapshot.cpu_percent}% during {latest_snapshot.name}",
                        metadata={
                            "duration_ms": latest_snapshot.duration_ms,
                            "top_functions": latest_snapshot.extra.get("top_functions", []) if latest_snapshot.extra else [],
                        },
                    )
                )
                regression |= severity == "critical"

        memory_finding = self._detect_memory_regression()
        if memory_finding:
            findings.append(memory_finding)
            regression |= memory_finding.severity == "critical"

        for insight in self._query_insights:
            if insight.query == "*":
                continue
            if insight.severity in {"warning", "critical"} or insight.avg_time_ms > 500:
                severity = insight.severity or ("warning" if insight.avg_time_ms > 500 else "info")
                findings.append(
                    BottleneckFinding(
                        category="database",
                        severity=severity,
                        description=f"Slow query detected ({insight.avg_time_ms:.1f}ms avg): {insight.query[:200]}",
                        metadata={
                            "recommendations": insight.recommendations,
                            "index_suggestions": insight.index_suggestions,
                            "execution_count": insight.execution_count,
                        },
                    )
                )
                regression |= severity == "critical"

        for stats in self._cache_stats:
            if stats.hit_ratio < self._cache_warning:
                severity = "critical" if stats.hit_ratio < self._cache_warning / 2 else "warning"
                findings.append(
                    BottleneckFinding(
                        category="cache",
                        severity=severity,
                        description=f"Cache hit ratio dropped to {stats.hit_ratio:.2f} for {stats.backend}",
                        metadata={
                            "hits": stats.hits,
                            "misses": stats.misses,
                            "evictions": stats.evictions,
                        },
                    )
                )
                regression |= severity == "critical"

        summary = self._build_summary(findings)
        return BottleneckReport(
            generated_at=datetime.now(timezone.utc),
            findings=findings,
            regression_detected=regression,
            summary=summary,
        )

    def reset(self) -> None:
        self._snapshots.clear()
        self._memory_samples.clear()
        self._query_insights.clear()
        self._cache_stats.clear()

    def _latest_snapshot(self) -> Optional[ProfilingSnapshot]:
        if not self._snapshots:
            return None
        return max(
            self._snapshots,
            key=lambda snap: snap.ended_at or snap.started_at,
        )

    def _detect_memory_regression(self) -> Optional[BottleneckFinding]:
        if len(self._memory_samples) < 2:
            return None
        samples = sorted(self._memory_samples, key=lambda s: s.timestamp)
        latest = samples[-1]
        baseline_values = [sample.rss_mb for sample in samples[:-1]]
        baseline = statistics.fmean(baseline_values)
        if baseline <= 0:
            return None
        delta = latest.rss_mb - baseline
        delta_percent = (delta / baseline) * 100
        if delta_percent < 10:
            return None
        severity = "critical" if delta_percent >= 25 else "warning"
        return BottleneckFinding(
            category="memory",
            severity=severity,
            description=f"Memory usage increased by {delta_percent:.1f}% (current {latest.rss_mb:.1f}MB)",
            metadata={
                "baseline_mb": round(baseline, 2),
                "current_mb": round(latest.rss_mb, 2),
                "peak_mb": latest.peak_mb,
            },
        )

    @staticmethod
    def _build_summary(findings: List[BottleneckFinding]) -> Optional[str]:
        if not findings:
            return "No bottlenecks detected"
        counts: Dict[str, int] = {}
        for finding in findings:
            counts[finding.category] = counts.get(finding.category, 0) + 1
        parts = [f"{category}:{count}" for category, count in sorted(counts.items())]
        return " | ".join(parts)
