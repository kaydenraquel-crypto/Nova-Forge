"""Database query optimization for Nova Forge.

This module provides query analysis and optimization capabilities
for improved database performance.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

from sqlalchemy import text, event
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool


@dataclass
class QueryStats:
    """Statistics for database queries."""

    query_hash: str
    query_template: str
    execution_count: int = 0
    total_time_ms: float = 0.0
    avg_time_ms: float = 0.0
    min_time_ms: float = float('inf')
    max_time_ms: float = 0.0
    last_executed: Optional[datetime] = None
    error_count: int = 0


@dataclass
class QueryAnalysisResult:
    """Result of query analysis."""

    query: str
    recommendations: List[str] = field(default_factory=list)
    severity: str = "info"  # info, warning, critical
    estimated_improvement: Optional[str] = None
    index_suggestions: List[str] = field(default_factory=list)


class QueryAnalyzer:
    """Analyzes SQL queries for performance optimization opportunities."""

    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize query analyzer."""
        self.logger = logger or logging.getLogger("nova_forge.query_analyzer")

        # Common anti-patterns
        self.anti_patterns = {
            r'SELECT \*': "Avoid SELECT * - specify only needed columns",
            r'(?i)WHERE.*LIKE\s+[\'"]%.*%[\'"]': "Leading wildcards prevent index usage",
            r'(?i)OR\s+.*OR': "Multiple OR conditions can be slow - consider UNION",
            r'(?i)WHERE.*UPPER\(': "Functions in WHERE clause prevent index usage",
            r'(?i)WHERE.*LOWER\(': "Functions in WHERE clause prevent index usage",
            r'(?i)ORDER BY.*RAND\(\)': "ORDER BY RAND() is very slow for large tables",
            r'(?i)DISTINCT': "DISTINCT can be expensive - ensure it's necessary",
            r'(?i)HAVING': "HAVING clause filters after grouping - prefer WHERE when possible"
        }

    def analyze_query(self, query: str) -> QueryAnalysisResult:
        """Analyze a query for optimization opportunities."""
        recommendations = []
        severity = "info"
        index_suggestions = []

        # Clean query for analysis
        clean_query = self._normalize_query(query)

        # Check for anti-patterns
        for pattern, recommendation in self.anti_patterns.items():
            if re.search(pattern, query, re.IGNORECASE):
                recommendations.append(recommendation)
                if "prevent index usage" in recommendation or "very slow" in recommendation:
                    severity = "critical"
                elif severity != "critical":
                    severity = "warning"

        # Analyze for missing indexes
        index_suggestions = self._suggest_indexes(query)

        # Estimate potential improvements
        estimated_improvement = self._estimate_improvement(query, recommendations)

        return QueryAnalysisResult(
            query=query,
            recommendations=recommendations,
            severity=severity,
            estimated_improvement=estimated_improvement,
            index_suggestions=index_suggestions
        )

    def _normalize_query(self, query: str) -> str:
        """Normalize query for analysis."""
        # Remove extra whitespace
        query = re.sub(r'\s+', ' ', query.strip())
        return query

    def _suggest_indexes(self, query: str) -> List[str]:
        """Suggest indexes based on WHERE clauses."""
        suggestions = []

        # Look for WHERE conditions
        where_match = re.search(r'WHERE\s+(.*?)(?:GROUP|ORDER|LIMIT|$)', query, re.IGNORECASE)
        if where_match:
            where_clause = where_match.group(1)

            # Find column references
            column_pattern = r'(\w+)\s*[=<>!]'
            columns = re.findall(column_pattern, where_clause, re.IGNORECASE)

            for column in columns:
                if column.upper() not in ['AND', 'OR', 'NOT', 'IN', 'EXISTS']:
                    suggestions.append(f"Consider index on column: {column}")

        # Look for JOIN conditions
        join_pattern = r'JOIN\s+\w+\s+ON\s+(\w+\.\w+)\s*=\s*(\w+\.\w+)'
        joins = re.findall(join_pattern, query, re.IGNORECASE)
        for left_col, right_col in joins:
            suggestions.append(f"Ensure indexes on join columns: {left_col}, {right_col}")

        return suggestions

    def _estimate_improvement(self, query: str, recommendations: List[str]) -> Optional[str]:
        """Estimate potential performance improvement."""
        if not recommendations:
            return None

        critical_issues = sum(1 for rec in recommendations if "prevent index usage" in rec or "very slow" in rec)
        warning_issues = len(recommendations) - critical_issues

        if critical_issues > 0:
            return "High (50-90% improvement possible)"
        elif warning_issues > 2:
            return "Medium (20-50% improvement possible)"
        elif warning_issues > 0:
            return "Low (5-20% improvement possible)"

        return None


class QueryOptimizer:
    """Database query optimizer with monitoring and caching."""

    def __init__(
        self,
        engine: Optional[Engine] = None,
        enable_monitoring: bool = True,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize query optimizer."""
        self.engine = engine
        self.enable_monitoring = enable_monitoring
        self.logger = logger or logging.getLogger("nova_forge.query_optimizer")

        self.query_stats: Dict[str, QueryStats] = {}
        self.analyzer = QueryAnalyzer(logger)

        if self.enable_monitoring and self.engine:
            self._setup_monitoring()

    def _setup_monitoring(self):
        """Setup database monitoring hooks."""

        @event.listens_for(self.engine, "before_cursor_execute")
        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            context._query_start_time = time.perf_counter()

        def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            if hasattr(context, '_query_start_time'):
                execution_time = (time.perf_counter() - context._query_start_time) * 1000
                self._record_query_stats(statement, execution_time, success=True)

        def handle_error(exception_context):
            statement = getattr(exception_context, 'statement', 'unknown')
            self._record_query_stats(statement, 0, success=False)

        try:
            event.listen(self.engine, 'after_cursor_execute', after_cursor_execute)
            event.listen(self.engine, 'handle_error', handle_error)
        except InvalidRequestError as exc:
            self.logger.debug('Skipping query monitoring events: %s', exc)

    def _record_query_stats(self, query: str, execution_time_ms: float, success: bool = True):
        """Record statistics for executed queries."""
        query_hash = self._hash_query(query)
        query_template = self._extract_query_template(query)

        if query_hash not in self.query_stats:
            self.query_stats[query_hash] = QueryStats(
                query_hash=query_hash,
                query_template=query_template
            )

        stats = self.query_stats[query_hash]

        if success:
            stats.execution_count += 1
            stats.total_time_ms += execution_time_ms
            stats.avg_time_ms = stats.total_time_ms / stats.execution_count
            stats.min_time_ms = min(stats.min_time_ms, execution_time_ms)
            stats.max_time_ms = max(stats.max_time_ms, execution_time_ms)
        else:
            stats.error_count += 1

        stats.last_executed = datetime.now(timezone.utc)

    def _hash_query(self, query: str) -> str:
        """Generate hash for query (normalize parameters)."""
        # Simple normalization - replace parameters with placeholders
        normalized = re.sub(r"'[^']*'", "'?'", query)
        normalized = re.sub(r'\b\d+\b', '?', normalized)
        return str(hash(normalized))

    def _extract_query_template(self, query: str) -> str:
        """Extract query template by removing specific values."""
        template = re.sub(r"'[^']*'", "'?'", query)
        template = re.sub(r'\b\d+\b', '?', template)
        return template

    def get_slow_queries(self, threshold_ms: float = 1000.0) -> List[QueryStats]:
        """Get queries that exceed the time threshold."""
        return [
            stats for stats in self.query_stats.values()
            if stats.avg_time_ms > threshold_ms
        ]

    def get_frequent_queries(self, min_count: int = 100) -> List[QueryStats]:
        """Get frequently executed queries."""
        return [
            stats for stats in self.query_stats.values()
            if stats.execution_count >= min_count
        ]

    def analyze_performance_issues(self) -> Dict[str, Any]:
        """Analyze current performance issues."""
        slow_queries = self.get_slow_queries()
        frequent_queries = self.get_frequent_queries()

        # Analyze slow queries
        slow_query_analyses = []
        for stats in slow_queries:
            analysis = self.analyzer.analyze_query(stats.query_template)
            slow_query_analyses.append({
                "stats": stats,
                "analysis": analysis
            })

        # Overall statistics
        total_queries = len(self.query_stats)
        total_executions = sum(stats.execution_count for stats in self.query_stats.values())
        total_errors = sum(stats.error_count for stats in self.query_stats.values())

        return {
            "summary": {
                "total_unique_queries": total_queries,
                "total_executions": total_executions,
                "total_errors": total_errors,
                "error_rate": total_errors / total_executions if total_executions > 0 else 0,
                "slow_queries_count": len(slow_queries),
                "frequent_queries_count": len(frequent_queries)
            },
            "slow_queries": slow_query_analyses,
            "recommendations": self._generate_recommendations(slow_queries, frequent_queries)
        }

    def _generate_recommendations(
        self,
        slow_queries: List[QueryStats],
        frequent_queries: List[QueryStats]
    ) -> List[str]:
        """Generate optimization recommendations."""
        recommendations = []

        if slow_queries:
            recommendations.append(f"Found {len(slow_queries)} slow queries - review and optimize")

        if frequent_queries:
            recommendations.append(f"Found {len(frequent_queries)} frequently executed queries - consider caching")

        # Connection pool recommendations
        if self.engine and hasattr(self.engine.pool, 'size'):
            pool_size = self.engine.pool.size()
            if pool_size < 10:
                recommendations.append("Consider increasing connection pool size for better concurrency")

        return recommendations

    def optimize_query(self, query: str) -> str:
        """Attempt to optimize a query automatically."""
        # Basic optimizations
        optimized = query

        # Remove unnecessary DISTINCT if already unique
        if "DISTINCT" in optimized.upper() and "GROUP BY" in optimized.upper():
            self.logger.warning("Query has both DISTINCT and GROUP BY - review if DISTINCT is needed")

        # Suggest query rewriting for common patterns
        # This is a simplified example - real optimization would be more complex
        if re.search(r'WHERE.*OR.*OR', optimized, re.IGNORECASE):
            self.logger.info("Consider rewriting multiple OR conditions using UNION")

        return optimized


__all__ = ["QueryOptimizer", "QueryAnalyzer", "QueryStats", "QueryAnalysisResult"]
