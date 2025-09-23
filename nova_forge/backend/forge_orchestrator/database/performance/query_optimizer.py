"""Query optimization and analysis for Nova Forge database operations."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from sqlalchemy import text, Engine, Connection
from sqlalchemy.orm import Session, Query
from sqlalchemy.sql import Select

logger = logging.getLogger("nova_forge.database.performance")


@dataclass
class QueryPlan:
    """Represents a database query execution plan."""

    query: str
    execution_time: Optional[float] = None
    plan_text: Optional[str] = None
    cost_estimate: Optional[float] = None
    rows_estimate: Optional[int] = None
    table_scans: List[str] = field(default_factory=list)
    index_usage: List[str] = field(default_factory=list)
    join_operations: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)


@dataclass
class QueryAnalysis:
    """Analysis results for a database query."""

    query: str
    complexity_score: int
    performance_rating: str  # excellent, good, fair, poor
    bottlenecks: List[str]
    optimization_suggestions: List[str]
    estimated_improvement: Optional[float] = None


class QueryAnalyzer:
    """Analyzes SQL queries for performance issues and optimization opportunities."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.dialect = engine.dialect.name

        # Query patterns that indicate potential performance issues
        self.performance_patterns = {
            'full_table_scan': [
                r'SELECT\s+\*\s+FROM\s+\w+\s+WHERE\s+\w+\s+LIKE\s+[\'"][^%]',
                r'SELECT\s+.*\s+FROM\s+\w+(?!\s+WHERE)',
            ],
            'missing_limit': [
                r'SELECT\s+.*\s+FROM\s+\w+\s+WHERE.*(?!LIMIT)',
            ],
            'inefficient_joins': [
                r'SELECT\s+.*\s+FROM\s+\w+\s+JOIN\s+\w+\s+ON\s+\w+\.\w+\s*=\s*\w+\.\w+.*JOIN',
                r'SELECT\s+.*\s+FROM\s+\w+,\s*\w+\s+WHERE',
            ],
            'subquery_in_select': [
                r'SELECT\s+.*\(\s*SELECT.*\)\s*,',
            ],
            'order_without_index': [
                r'ORDER\s+BY\s+\w+\s+DESC',
                r'ORDER\s+BY\s+[^)]*\)',
            ],
        }

    def analyze_query(self, query: str) -> QueryAnalysis:
        """Analyze a SQL query for performance characteristics."""
        query = query.strip()
        bottlenecks = []
        suggestions = []
        complexity_score = 0

        # Check for performance anti-patterns
        for pattern_type, patterns in self.performance_patterns.items():
            for pattern in patterns:
                if re.search(pattern, query, re.IGNORECASE):
                    complexity_score += 2
                    if pattern_type == 'full_table_scan':
                        bottlenecks.append("Potential full table scan detected")
                        suggestions.append("Add appropriate WHERE clauses and indexes")
                    elif pattern_type == 'missing_limit':
                        bottlenecks.append("Query without LIMIT clause")
                        suggestions.append("Add LIMIT clause to prevent large result sets")
                    elif pattern_type == 'inefficient_joins':
                        bottlenecks.append("Potentially inefficient JOIN operations")
                        suggestions.append("Review JOIN conditions and ensure proper indexing")
                    elif pattern_type == 'subquery_in_select':
                        bottlenecks.append("Subquery in SELECT clause")
                        suggestions.append("Consider using JOINs instead of subqueries")
                    elif pattern_type == 'order_without_index':
                        bottlenecks.append("ORDER BY without supporting index")
                        suggestions.append("Add index on ORDER BY columns")

        # Analyze query structure
        query_upper = query.upper()

        # Count JOINs
        join_count = len(re.findall(r'\bJOIN\b', query_upper))
        complexity_score += join_count

        # Count subqueries
        subquery_count = len(re.findall(r'\(\s*SELECT', query_upper))
        complexity_score += subquery_count * 2

        # Check for DISTINCT
        if 'DISTINCT' in query_upper:
            complexity_score += 1
            suggestions.append("Consider if DISTINCT is necessary - it requires sorting")

        # Check for GROUP BY
        if 'GROUP BY' in query_upper:
            complexity_score += 1
            suggestions.append("Ensure GROUP BY columns are indexed")

        # Determine performance rating
        if complexity_score <= 2:
            performance_rating = "excellent"
        elif complexity_score <= 5:
            performance_rating = "good"
        elif complexity_score <= 8:
            performance_rating = "fair"
        else:
            performance_rating = "poor"

        return QueryAnalysis(
            query=query,
            complexity_score=complexity_score,
            performance_rating=performance_rating,
            bottlenecks=bottlenecks,
            optimization_suggestions=suggestions,
        )

    def get_query_plan(self, query: str, session: Optional[Session] = None) -> QueryPlan:
        """Get execution plan for a query."""
        start_time = time.time()

        if session:
            conn = session.connection()
        else:
            conn = self.engine.connect()

        try:
            plan = QueryPlan(query=query)

            if self.dialect == 'sqlite':
                # SQLite EXPLAIN QUERY PLAN
                explain_query = f"EXPLAIN QUERY PLAN {query}"
                result = conn.execute(text(explain_query))
                plan_rows = result.fetchall()
                plan.plan_text = "\n".join([str(row) for row in plan_rows])

                # Analyze SQLite plan
                for row in plan_rows:
                    row_str = str(row)
                    if 'SCAN TABLE' in row_str:
                        table_name = re.search(r'SCAN TABLE (\w+)', row_str)
                        if table_name:
                            plan.table_scans.append(table_name.group(1))
                    elif 'USING INDEX' in row_str:
                        index_name = re.search(r'USING INDEX (\w+)', row_str)
                        if index_name:
                            plan.index_usage.append(index_name.group(1))

            elif self.dialect == 'postgresql':
                # PostgreSQL EXPLAIN
                explain_query = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}"
                result = conn.execute(text(explain_query))
                plan_data = result.fetchone()[0]
                plan.plan_text = str(plan_data)
                # Parse PostgreSQL JSON plan...

            elif self.dialect == 'mysql':
                # MySQL EXPLAIN
                explain_query = f"EXPLAIN FORMAT=JSON {query}"
                result = conn.execute(text(explain_query))
                plan_data = result.fetchone()[0]
                plan.plan_text = str(plan_data)

            # Record execution time
            plan.execution_time = time.time() - start_time

            # Generate suggestions based on plan
            if plan.table_scans:
                plan.suggestions.append(f"Table scans detected on: {', '.join(plan.table_scans)}")
                plan.suggestions.append("Consider adding indexes on frequently queried columns")

            if not plan.index_usage and 'WHERE' in query.upper():
                plan.suggestions.append("No index usage detected - consider adding appropriate indexes")

            return plan

        except Exception as e:
            logger.warning(f"Could not get query plan: {e}")
            plan.execution_time = time.time() - start_time
            return plan

        finally:
            if not session:
                conn.close()


class QueryOptimizer:
    """Optimizes database queries and provides performance recommendations."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.analyzer = QueryAnalyzer(engine)
        self.query_cache: Dict[str, QueryPlan] = {}
        self.optimization_rules = self._load_optimization_rules()

    def _load_optimization_rules(self) -> Dict[str, List[str]]:
        """Load query optimization rules."""
        return {
            'SELECT_STAR': [
                "Replace SELECT * with specific column names",
                "Only select columns that are actually needed",
            ],
            'MISSING_WHERE': [
                "Add WHERE clause to filter results",
                "Use appropriate conditions to limit result set",
            ],
            'MISSING_LIMIT': [
                "Add LIMIT clause to prevent large result sets",
                "Consider pagination for large datasets",
            ],
            'INEFFICIENT_JOIN': [
                "Ensure JOIN conditions use indexed columns",
                "Consider the order of JOINs for optimal performance",
            ],
            'SUBQUERY_OPTIMIZATION': [
                "Convert correlated subqueries to JOINs where possible",
                "Use EXISTS instead of IN for better performance",
            ],
            'INDEX_HINTS': [
                "Add indexes on frequently filtered columns",
                "Consider composite indexes for multi-column conditions",
            ],
        }

    def optimize_query(self, query: str) -> Dict[str, Any]:
        """Optimize a SQL query and provide recommendations."""
        analysis = self.analyzer.analyze_query(query)
        plan = self.analyzer.get_query_plan(query)

        # Generate specific optimizations
        optimizations = []

        # Check for SELECT *
        if re.search(r'SELECT\s+\*', query, re.IGNORECASE):
            optimizations.extend(self.optimization_rules['SELECT_STAR'])

        # Check for missing WHERE clause
        if not re.search(r'\bWHERE\b', query, re.IGNORECASE):
            optimizations.extend(self.optimization_rules['MISSING_WHERE'])

        # Check for missing LIMIT
        if not re.search(r'\bLIMIT\b', query, re.IGNORECASE):
            optimizations.extend(self.optimization_rules['MISSING_LIMIT'])

        # Combine all suggestions
        all_suggestions = list(set(
            analysis.optimization_suggestions +
            plan.suggestions +
            optimizations
        ))

        return {
            'original_query': query,
            'analysis': analysis,
            'execution_plan': plan,
            'optimizations': all_suggestions,
            'performance_score': self._calculate_performance_score(analysis, plan),
            'estimated_improvement': self._estimate_improvement(analysis, plan),
        }

    def _calculate_performance_score(self, analysis: QueryAnalysis, plan: QueryPlan) -> int:
        """Calculate overall performance score (0-100)."""
        base_score = 100

        # Deduct points for complexity
        base_score -= analysis.complexity_score * 5

        # Deduct points for bottlenecks
        base_score -= len(analysis.bottlenecks) * 10

        # Deduct points for table scans
        base_score -= len(plan.table_scans) * 15

        # Add points for index usage
        base_score += len(plan.index_usage) * 5

        return max(0, min(100, base_score))

    def _estimate_improvement(self, analysis: QueryAnalysis, plan: QueryPlan) -> float:
        """Estimate potential performance improvement percentage."""
        if analysis.performance_rating == 'excellent':
            return 0.05  # 5% improvement possible
        elif analysis.performance_rating == 'good':
            return 0.15  # 15% improvement possible
        elif analysis.performance_rating == 'fair':
            return 0.40  # 40% improvement possible
        else:
            return 0.70  # 70% improvement possible

    def analyze_slow_queries(self, session: Session, threshold_ms: float = 1000) -> List[Dict[str, Any]]:
        """Analyze slow queries from the database."""
        slow_queries = []

        # This would typically analyze query logs or performance schemas
        # For now, we'll provide a framework for future implementation

        return slow_queries

    def recommend_indexes(self, table_name: str, session: Session) -> List[Dict[str, Any]]:
        """Recommend indexes for a specific table."""
        recommendations = []

        try:
            # Analyze table usage patterns
            # This would typically involve analyzing query logs and access patterns

            # For now, provide basic recommendations based on common patterns
            basic_recommendations = [
                {
                    'table': table_name,
                    'columns': ['created_at'],
                    'type': 'single_column',
                    'reason': 'Frequently used in date range queries',
                    'priority': 'high',
                },
                {
                    'table': table_name,
                    'columns': ['status'],
                    'type': 'single_column',
                    'reason': 'Frequently used in filtering operations',
                    'priority': 'high',
                },
                {
                    'table': table_name,
                    'columns': ['status', 'created_at'],
                    'type': 'composite',
                    'reason': 'Common combination in WHERE clauses',
                    'priority': 'medium',
                },
            ]

            recommendations.extend(basic_recommendations)

        except Exception as e:
            logger.error(f"Error analyzing table {table_name}: {e}")

        return recommendations

    def get_query_statistics(self) -> Dict[str, Any]:
        """Get query performance statistics."""
        return {
            'total_queries_analyzed': len(self.query_cache),
            'cache_hit_ratio': 0.0,  # Would be calculated from actual usage
            'average_execution_time': 0.0,  # Would be calculated from execution times
            'slow_query_count': 0,  # Would be calculated from threshold
        }