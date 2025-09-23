"""Query performance monitoring and optimization helpers."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

from ..optimization.query_optimizer import (
    QueryOptimizer,
    QueryStats,
    QueryAnalysisResult,
)

logger = logging.getLogger(__name__)


@dataclass
class QueryInsight:
    """Aggregated statistics and recommendations for a query."""

    query: str
    avg_time_ms: float
    execution_count: int
    severity: str
    recommendations: List[str] = field(default_factory=list)
    index_suggestions: List[str] = field(default_factory=list)
    last_executed: Optional[datetime] = None
    extra: Dict[str, Any] = field(default_factory=dict)


class QueryPerformanceMonitor:
    """Wraps SQLAlchemy engines to collect performance insights."""

    def __init__(
        self,
        engine: Optional[Any] = None,
        *,
        enable_monitoring: bool = True,
    ) -> None:
        self._optimizer: Optional[QueryOptimizer] = None
        self._insights: Dict[str, QueryInsight] = {}
        self._engine: Optional[Any] = None
        self._enable_monitoring = enable_monitoring
        if engine is not None:
            self.instrument(engine)

    def instrument(self, engine: Any) -> None:
        """Attach listeners to a SQLAlchemy engine."""
        if engine is None:
            raise ValueError("Engine is required for instrumentation")
        self.reset()
        self._engine = engine
        self._optimizer = QueryOptimizer(engine=engine, enable_monitoring=self._enable_monitoring)

    def collect_insights(self) -> List[QueryInsight]:
        """Refresh cached insights based on recorded statistics."""
        if not self._optimizer:
            return []

        analysis = self._optimizer.analyze_performance_issues()
        slow_queries = analysis.get("slow_queries", [])
        findings: List[QueryInsight] = []

        self._insights.clear()
        for entry in slow_queries:
            stats: QueryStats = entry.get("stats")
            detail: QueryAnalysisResult = entry.get("analysis")
            if not stats:
                continue
            insight = QueryInsight(
                query=stats.query_template,
                avg_time_ms=stats.avg_time_ms,
                execution_count=stats.execution_count,
                severity=detail.severity if detail else "info",
                recommendations=list(detail.recommendations) if detail else [],
                index_suggestions=list(detail.index_suggestions) if detail else [],
                last_executed=stats.last_executed,
                extra={
                    "min_time_ms": stats.min_time_ms,
                    "max_time_ms": stats.max_time_ms,
                    "total_time_ms": stats.total_time_ms,
                    "error_count": stats.error_count,
                },
            )
            key = stats.query_hash
            self._insights[key] = insight
            findings.append(insight)

        # Provide general recommendations in a synthetic entry
        general_recs = analysis.get("recommendations")
        if general_recs:
            general_insight = QueryInsight(
                query="*",
                avg_time_ms=0.0,
                execution_count=0,
                severity="info",
                recommendations=list(general_recs),
                index_suggestions=[],
                extra={"type": "summary"},
            )
            findings.append(general_insight)

        return findings

    def summarize(self, limit: int = 10) -> List[QueryInsight]:
        """Return the top slow queries."""
        findings = self.collect_insights()
        filtered = [f for f in findings if f.query != "*"]
        filtered.sort(key=lambda insight: insight.avg_time_ms, reverse=True)
        return filtered[:limit]

    def iter_insights(self) -> Iterable[QueryInsight]:
        """Iterate over cached insights."""
        return tuple(self._insights.values())

    def reset(self) -> None:
        """Clear collected insights and detach instrumentation."""
        self._insights.clear()
        self._optimizer = None
        self._engine = None
