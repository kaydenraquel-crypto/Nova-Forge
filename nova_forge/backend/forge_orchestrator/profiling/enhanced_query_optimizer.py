"""Enhanced query optimization with intelligent analysis and suggestions."""

from __future__ import annotations

import hashlib
import logging
import re
import statistics
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import sqlparse
from sqlparse import sql, tokens as T

logger = logging.getLogger(__name__)

__all__ = ["EnhancedQueryOptimizer", "QueryProfiler", "QueryPlanAnalyzer", "IndexSuggestionEngine"]


@dataclass
class QueryExecution:
    """Represents a single query execution."""
    query_hash: str
    query_text: str
    execution_time_ms: float
    timestamp: datetime
    parameters: Optional[Dict[str, Any]] = None
    row_count: Optional[int] = None
    plan: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    connection_info: Optional[Dict[str, Any]] = None


@dataclass
class QueryPattern:
    """Represents a pattern of query executions."""
    pattern_hash: str
    template: str
    execution_count: int
    total_time_ms: float
    avg_time_ms: float
    min_time_ms: float
    max_time_ms: float
    p95_time_ms: float
    error_count: int
    first_seen: datetime
    last_seen: datetime
    parameter_variations: Set[str] = field(default_factory=set)
    execution_history: deque = field(default_factory=lambda: deque(maxlen=100))


@dataclass
class OptimizationSuggestion:
    """Represents an optimization suggestion for a query."""
    query_hash: str
    suggestion_type: str
    priority: int  # 1-5, where 1 is highest priority
    title: str
    description: str
    expected_improvement: str
    implementation_effort: str  # low, medium, high
    sql_changes: Optional[str] = None
    index_suggestions: List[str] = field(default_factory=list)
    confidence_score: float = 0.0


class QueryNormalizer:
    """Normalizes SQL queries for pattern recognition."""

    def __init__(self) -> None:
        # Common patterns to replace with placeholders
        self._patterns = [
            (re.compile(r'\b\d+\b'), '?'),  # Numbers
            (re.compile(r"'[^']*'"), '?'),  # String literals
            (re.compile(r'"[^"]*"'), '?'),  # Quoted strings
            (re.compile(r'\s+'), ' '),  # Multiple whitespace
            (re.compile(r'\s*,\s*'), ', '),  # Comma spacing
            (re.compile(r'\s*=\s*'), ' = '),  # Equal spacing
        ]

    def normalize(self, query: str) -> str:
        """Normalize a query to a template pattern."""
        # Remove comments
        query = re.sub(r'--.*?$', '', query, flags=re.MULTILINE)
        query = re.sub(r'/\*.*?\*/', '', query, flags=re.DOTALL)

        # Apply normalization patterns
        for pattern, replacement in self._patterns:
            query = pattern.sub(replacement, query)

        # Normalize case and whitespace
        query = ' '.join(query.strip().split()).upper()

        return query

    def extract_table_names(self, query: str) -> Set[str]:
        """Extract table names from a query."""
        tables = set()

        try:
            parsed = sqlparse.parse(query)[0]
            self._extract_tables_from_token(parsed, tables)
        except Exception as e:
            logger.debug("Failed to parse query for table extraction: %s", e)

        return tables

    def _extract_tables_from_token(self, token, tables: Set[str]) -> None:
        """Recursively extract table names from SQL tokens."""
        if hasattr(token, 'tokens'):
            for subtoken in token.tokens:
                self._extract_tables_from_token(subtoken, tables)
        elif token.ttype is T.Name:
            # Simple heuristic: names after FROM, JOIN, UPDATE, etc.
            tables.add(str(token).strip())


class QueryPlanAnalyzer:
    """Analyzes query execution plans for optimization opportunities."""

    def __init__(self) -> None:
        self._cost_thresholds = {
            "seq_scan_rows": 10000,
            "nested_loop_cost": 1000,
            "sort_cost": 500,
            "hash_cost": 100,
        }

    def analyze_plan(self, plan: Dict[str, Any]) -> List[OptimizationSuggestion]:
        """Analyze a query execution plan and suggest optimizations."""
        suggestions = []

        if not plan:
            return suggestions

        # Check for expensive operations
        suggestions.extend(self._check_expensive_operations(plan))
        suggestions.extend(self._check_missing_indexes(plan))
        suggestions.extend(self._check_inefficient_joins(plan))
        suggestions.extend(self._check_sorting_issues(plan))

        return suggestions

    def _check_expensive_operations(self, plan: Dict[str, Any]) -> List[OptimizationSuggestion]:
        """Check for expensive operations in the query plan."""
        suggestions = []

        # This is a simplified analysis - real implementation would parse
        # database-specific execution plans (PostgreSQL EXPLAIN, MySQL EXPLAIN, etc.)

        # Look for sequential scans on large tables
        if "Seq Scan" in str(plan) and "rows=" in str(plan):
            try:
                # Extract row count (simplified)
                rows_match = re.search(r'rows=(\d+)', str(plan))
                if rows_match:
                    rows = int(rows_match.group(1))
                    if rows > self._cost_thresholds["seq_scan_rows"]:
                        suggestions.append(OptimizationSuggestion(
                            query_hash="",
                            suggestion_type="index_missing",
                            priority=1,
                            title="Sequential Scan on Large Table",
                            description=f"Sequential scan processing {rows} rows detected",
                            expected_improvement="50-90% performance improvement",
                            implementation_effort="low",
                            confidence_score=0.9,
                        ))
            except (ValueError, AttributeError):
                pass

        return suggestions

    def _check_missing_indexes(self, plan: Dict[str, Any]) -> List[OptimizationSuggestion]:
        """Check for missing indexes based on plan analysis."""
        suggestions = []

        plan_str = str(plan).lower()

        # Look for filter conditions without index usage
        if "filter:" in plan_str and "index" not in plan_str:
            suggestions.append(OptimizationSuggestion(
                query_hash="",
                suggestion_type="index_missing",
                priority=2,
                title="Missing Index for Filter Condition",
                description="Query uses filter conditions without index support",
                expected_improvement="30-70% performance improvement",
                implementation_effort="low",
                confidence_score=0.7,
            ))

        return suggestions

    def _check_inefficient_joins(self, plan: Dict[str, Any]) -> List[OptimizationSuggestion]:
        """Check for inefficient join operations."""
        suggestions = []

        plan_str = str(plan).lower()

        # Look for nested loop joins that might be inefficient
        if "nested loop" in plan_str and "hash join" not in plan_str:
            suggestions.append(OptimizationSuggestion(
                query_hash="",
                suggestion_type="join_optimization",
                priority=2,
                title="Inefficient Join Strategy",
                description="Nested loop join detected - consider hash or merge join",
                expected_improvement="20-50% performance improvement",
                implementation_effort="medium",
                confidence_score=0.6,
            ))

        return suggestions

    def _check_sorting_issues(self, plan: Dict[str, Any]) -> List[OptimizationSuggestion]:
        """Check for expensive sorting operations."""
        suggestions = []

        plan_str = str(plan).lower()

        # Look for expensive sort operations
        if "sort" in plan_str and "external" in plan_str:
            suggestions.append(OptimizationSuggestion(
                query_hash="",
                suggestion_type="sort_optimization",
                priority=3,
                title="Expensive Sort Operation",
                description="External sort detected - may benefit from index or memory tuning",
                expected_improvement="10-30% performance improvement",
                implementation_effort="medium",
                confidence_score=0.5,
            ))

        return suggestions


class IndexSuggestionEngine:
    """Suggests database indexes based on query patterns."""

    def __init__(self) -> None:
        self._table_columns: Dict[str, Set[str]] = defaultdict(set)
        self._query_patterns: Dict[str, QueryPattern] = {}

    def analyze_query_for_indexes(self, query: str, execution_time_ms: float) -> List[str]:
        """Analyze a single query and suggest indexes."""
        suggestions = []

        # Only suggest indexes for slow queries
        if execution_time_ms < 100:  # Less than 100ms
            return suggestions

        try:
            parsed = sqlparse.parse(query)[0]
            conditions = self._extract_where_conditions(parsed)
            order_by_columns = self._extract_order_by_columns(parsed)
            join_conditions = self._extract_join_conditions(parsed)

            # Suggest indexes for WHERE conditions
            for table, columns in conditions.items():
                if len(columns) == 1:
                    col = list(columns)[0]
                    suggestions.append(f"CREATE INDEX idx_{table}_{col} ON {table} ({col})")
                elif len(columns) > 1:
                    cols = ", ".join(sorted(columns))
                    suggestions.append(f"CREATE INDEX idx_{table}_composite ON {table} ({cols})")

            # Suggest indexes for ORDER BY
            for table, columns in order_by_columns.items():
                cols = ", ".join(columns)
                suggestions.append(f"CREATE INDEX idx_{table}_order ON {table} ({cols})")

            # Suggest indexes for JOIN conditions
            for table, columns in join_conditions.items():
                for col in columns:
                    suggestions.append(f"CREATE INDEX idx_{table}_{col}_join ON {table} ({col})")

        except Exception as e:
            logger.debug("Failed to analyze query for index suggestions: %s", e)

        return suggestions

    def _extract_where_conditions(self, parsed) -> Dict[str, Set[str]]:
        """Extract WHERE condition columns by table."""
        conditions = defaultdict(set)
        # Simplified extraction - real implementation would parse SQL AST
        return conditions

    def _extract_order_by_columns(self, parsed) -> Dict[str, List[str]]:
        """Extract ORDER BY columns by table."""
        order_columns = defaultdict(list)
        # Simplified extraction - real implementation would parse SQL AST
        return order_columns

    def _extract_join_conditions(self, parsed) -> Dict[str, Set[str]]:
        """Extract JOIN condition columns by table."""
        join_conditions = defaultdict(set)
        # Simplified extraction - real implementation would parse SQL AST
        return join_conditions


class QueryProfiler:
    """Profiles query performance and identifies patterns."""

    def __init__(
        self,
        max_patterns: int = 1000,
        slow_query_threshold_ms: float = 100.0,
        analysis_window_minutes: int = 60,
    ) -> None:
        self._max_patterns = max_patterns
        self._slow_query_threshold_ms = slow_query_threshold_ms
        self._analysis_window_minutes = analysis_window_minutes

        self._patterns: Dict[str, QueryPattern] = {}
        self._recent_executions: deque = deque(maxlen=10000)
        self._lock = threading.RLock()

        self._normalizer = QueryNormalizer()
        self._plan_analyzer = QueryPlanAnalyzer()
        self._index_engine = IndexSuggestionEngine()

    def record_execution(self, execution: QueryExecution) -> None:
        """Record a query execution for analysis."""
        with self._lock:
            # Normalize query to pattern
            normalized = self._normalizer.normalize(execution.query_text)
            pattern_hash = hashlib.sha256(normalized.encode()).hexdigest()[:16]

            # Update or create pattern
            if pattern_hash not in self._patterns:
                if len(self._patterns) >= self._max_patterns:
                    # Remove oldest pattern
                    oldest_pattern = min(self._patterns.values(), key=lambda p: p.last_seen)
                    del self._patterns[oldest_pattern.pattern_hash]

                self._patterns[pattern_hash] = QueryPattern(
                    pattern_hash=pattern_hash,
                    template=normalized,
                    execution_count=0,
                    total_time_ms=0.0,
                    avg_time_ms=0.0,
                    min_time_ms=float('inf'),
                    max_time_ms=0.0,
                    p95_time_ms=0.0,
                    error_count=0,
                    first_seen=execution.timestamp,
                    last_seen=execution.timestamp,
                )

            pattern = self._patterns[pattern_hash]

            # Update pattern statistics
            pattern.execution_count += 1
            pattern.total_time_ms += execution.execution_time_ms
            pattern.avg_time_ms = pattern.total_time_ms / pattern.execution_count
            pattern.min_time_ms = min(pattern.min_time_ms, execution.execution_time_ms)
            pattern.max_time_ms = max(pattern.max_time_ms, execution.execution_time_ms)
            pattern.last_seen = execution.timestamp

            if execution.error:
                pattern.error_count += 1

            # Add to execution history for percentile calculation
            pattern.execution_history.append(execution.execution_time_ms)

            # Calculate P95
            if len(pattern.execution_history) >= 10:
                sorted_times = sorted(pattern.execution_history)
                p95_index = int(len(sorted_times) * 0.95)
                pattern.p95_time_ms = sorted_times[p95_index]

            # Track parameter variations
            if execution.parameters:
                param_signature = str(sorted(execution.parameters.keys()))
                pattern.parameter_variations.add(param_signature)

            # Store recent execution
            self._recent_executions.append(execution)

    def get_slow_queries(self, limit: int = 20) -> List[QueryPattern]:
        """Get the slowest query patterns."""
        with self._lock:
            slow_patterns = [
                pattern for pattern in self._patterns.values()
                if pattern.avg_time_ms >= self._slow_query_threshold_ms
            ]

            # Sort by average time, then by frequency
            slow_patterns.sort(
                key=lambda p: (p.avg_time_ms, p.execution_count),
                reverse=True
            )

            return slow_patterns[:limit]

    def get_frequent_queries(self, limit: int = 20) -> List[QueryPattern]:
        """Get the most frequently executed query patterns."""
        with self._lock:
            patterns = list(self._patterns.values())
            patterns.sort(key=lambda p: p.execution_count, reverse=True)
            return patterns[:limit]

    def analyze_query_performance(self, pattern_hash: str) -> Optional[Dict[str, Any]]:
        """Analyze performance for a specific query pattern."""
        with self._lock:
            pattern = self._patterns.get(pattern_hash)
            if not pattern:
                return None

            recent_executions = [
                ex for ex in self._recent_executions
                if self._normalizer.normalize(ex.query_text) == pattern.template
                and (datetime.now(timezone.utc) - ex.timestamp).total_seconds() < (self._analysis_window_minutes * 60)
            ]

            if not recent_executions:
                return None

            # Analyze performance trends
            execution_times = [ex.execution_time_ms for ex in recent_executions]
            execution_times.sort()

            analysis = {
                "pattern_hash": pattern_hash,
                "template": pattern.template,
                "recent_execution_count": len(recent_executions),
                "performance_stats": {
                    "min_ms": min(execution_times),
                    "max_ms": max(execution_times),
                    "median_ms": execution_times[len(execution_times) // 2],
                    "p95_ms": execution_times[int(len(execution_times) * 0.95)] if len(execution_times) > 20 else execution_times[-1],
                    "p99_ms": execution_times[int(len(execution_times) * 0.99)] if len(execution_times) > 100 else execution_times[-1],
                },
                "trend_analysis": self._analyze_performance_trend(execution_times),
                "error_rate": pattern.error_count / pattern.execution_count if pattern.execution_count > 0 else 0,
            }

            return analysis

    def _analyze_performance_trend(self, execution_times: List[float]) -> Dict[str, Any]:
        """Analyze performance trends in execution times."""
        if len(execution_times) < 10:
            return {"trend": "insufficient_data"}

        # Split into first and second half for trend analysis
        mid_point = len(execution_times) // 2
        first_half = execution_times[:mid_point]
        second_half = execution_times[mid_point:]

        first_avg = statistics.mean(first_half)
        second_avg = statistics.mean(second_half)

        if second_avg > first_avg * 1.2:  # 20% degradation
            trend = "degrading"
        elif second_avg < first_avg * 0.8:  # 20% improvement
            trend = "improving"
        else:
            trend = "stable"

        return {
            "trend": trend,
            "first_half_avg_ms": first_avg,
            "second_half_avg_ms": second_avg,
            "change_percent": ((second_avg - first_avg) / first_avg) * 100 if first_avg > 0 else 0,
        }

    def get_optimization_suggestions(self, pattern_hash: str) -> List[OptimizationSuggestion]:
        """Get optimization suggestions for a specific query pattern."""
        with self._lock:
            pattern = self._patterns.get(pattern_hash)
            if not pattern:
                return []

            suggestions = []

            # Get recent execution for plan analysis
            recent_execution = None
            for ex in reversed(self._recent_executions):
                if self._normalizer.normalize(ex.query_text) == pattern.template:
                    recent_execution = ex
                    break

            # Analyze execution plan if available
            if recent_execution and recent_execution.plan:
                plan_suggestions = self._plan_analyzer.analyze_plan(recent_execution.plan)
                for suggestion in plan_suggestions:
                    suggestion.query_hash = pattern_hash
                    suggestions.append(suggestion)

            # Suggest indexes based on query pattern
            if pattern.avg_time_ms >= self._slow_query_threshold_ms:
                index_suggestions = self._index_engine.analyze_query_for_indexes(
                    pattern.template, pattern.avg_time_ms
                )

                if index_suggestions:
                    suggestions.append(OptimizationSuggestion(
                        query_hash=pattern_hash,
                        suggestion_type="index_creation",
                        priority=1 if pattern.avg_time_ms > 1000 else 2,
                        title="Missing Database Indexes",
                        description="Query would benefit from additional indexes",
                        expected_improvement="30-80% performance improvement",
                        implementation_effort="low",
                        index_suggestions=index_suggestions,
                        confidence_score=0.8,
                    ))

            # Suggest query rewriting for very slow queries
            if pattern.avg_time_ms > 5000:  # > 5 seconds
                suggestions.append(OptimizationSuggestion(
                    query_hash=pattern_hash,
                    suggestion_type="query_rewrite",
                    priority=1,
                    title="Query Rewrite Recommended",
                    description="Very slow query may benefit from rewriting or breaking into smaller operations",
                    expected_improvement="50-90% performance improvement",
                    implementation_effort="high",
                    confidence_score=0.6,
                ))

            return suggestions

    def export_performance_report(self) -> Dict[str, Any]:
        """Export a comprehensive performance report."""
        with self._lock:
            slow_queries = self.get_slow_queries(10)
            frequent_queries = self.get_frequent_queries(10)

            total_executions = sum(p.execution_count for p in self._patterns.values())
            total_time = sum(p.total_time_ms for p in self._patterns.values())

            report = {
                "summary": {
                    "total_query_patterns": len(self._patterns),
                    "total_executions": total_executions,
                    "total_time_ms": total_time,
                    "avg_query_time_ms": total_time / total_executions if total_executions > 0 else 0,
                    "slow_query_threshold_ms": self._slow_query_threshold_ms,
                    "analysis_window_minutes": self._analysis_window_minutes,
                },
                "slow_queries": [
                    {
                        "pattern_hash": p.pattern_hash,
                        "template": p.template,
                        "avg_time_ms": p.avg_time_ms,
                        "execution_count": p.execution_count,
                        "error_count": p.error_count,
                        "suggestions": len(self.get_optimization_suggestions(p.pattern_hash)),
                    }
                    for p in slow_queries
                ],
                "frequent_queries": [
                    {
                        "pattern_hash": p.pattern_hash,
                        "template": p.template,
                        "execution_count": p.execution_count,
                        "avg_time_ms": p.avg_time_ms,
                    }
                    for p in frequent_queries
                ],
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }

            return report


class EnhancedQueryOptimizer:
    """Enhanced query optimizer with comprehensive analysis capabilities."""

    def __init__(
        self,
        engine: Any = None,
        slow_query_threshold_ms: float = 100.0,
        enable_plan_analysis: bool = True,
    ) -> None:
        self._engine = engine
        self._profiler = QueryProfiler(slow_query_threshold_ms=slow_query_threshold_ms)
        self._enable_plan_analysis = enable_plan_analysis

        # Hook into SQLAlchemy events if engine is provided
        if engine:
            self._setup_engine_monitoring()

    def _setup_engine_monitoring(self) -> None:
        """Setup SQLAlchemy event listeners for automatic query monitoring."""
        try:
            from sqlalchemy import event

            @event.listens_for(self._engine, "before_cursor_execute")
            def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                context._query_start_time = time.time()

            @event.listens_for(self._engine, "after_cursor_execute")
            def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                execution_time_ms = (time.time() - context._query_start_time) * 1000

                execution = QueryExecution(
                    query_hash="",  # Will be computed by profiler
                    query_text=statement,
                    execution_time_ms=execution_time_ms,
                    timestamp=datetime.now(timezone.utc),
                    parameters=parameters if not executemany else None,
                    row_count=cursor.rowcount if hasattr(cursor, 'rowcount') else None,
                )

                self._profiler.record_execution(execution)

        except ImportError:
            logger.warning("SQLAlchemy not available for automatic query monitoring")

    def record_query_execution(
        self,
        query: str,
        execution_time_ms: float,
        parameters: Optional[Dict[str, Any]] = None,
        row_count: Optional[int] = None,
        plan: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> None:
        """Manually record a query execution for analysis."""
        execution = QueryExecution(
            query_hash="",  # Will be computed by profiler
            query_text=query,
            execution_time_ms=execution_time_ms,
            timestamp=datetime.now(timezone.utc),
            parameters=parameters,
            row_count=row_count,
            plan=plan,
            error=error,
        )

        self._profiler.record_execution(execution)

    def get_performance_insights(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get performance insights for slow queries."""
        slow_queries = self._profiler.get_slow_queries(limit)

        insights = []
        for query in slow_queries:
            analysis = self._profiler.analyze_query_performance(query.pattern_hash)
            suggestions = self._profiler.get_optimization_suggestions(query.pattern_hash)

            insight = {
                "query_info": {
                    "pattern_hash": query.pattern_hash,
                    "template": query.template,
                    "execution_count": query.execution_count,
                    "avg_time_ms": query.avg_time_ms,
                    "p95_time_ms": query.p95_time_ms,
                    "error_count": query.error_count,
                },
                "performance_analysis": analysis,
                "optimization_suggestions": [
                    {
                        "type": s.suggestion_type,
                        "priority": s.priority,
                        "title": s.title,
                        "description": s.description,
                        "expected_improvement": s.expected_improvement,
                        "implementation_effort": s.implementation_effort,
                        "confidence_score": s.confidence_score,
                        "index_suggestions": s.index_suggestions,
                    }
                    for s in suggestions
                ],
            }

            insights.append(insight)

        return insights

    def export_optimization_report(self) -> Dict[str, Any]:
        """Export a comprehensive optimization report."""
        return self._profiler.export_performance_report()

    def reset_analysis(self) -> None:
        """Reset all analysis data."""
        self._profiler._patterns.clear()
        self._profiler._recent_executions.clear()