"""Index analysis and optimization for Nova Forge database."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy import text, Engine, MetaData, Table, Index
from sqlalchemy.orm import Session

logger = logging.getLogger("nova_forge.database.performance")


@dataclass
class IndexRecommendation:
    """Represents a database index recommendation."""

    table_name: str
    column_names: List[str]
    index_type: str  # btree, hash, gin, gist, etc.
    priority: str    # high, medium, low
    reason: str
    estimated_benefit: float  # 0.0 to 1.0
    creation_cost: str  # low, medium, high
    existing_index: Optional[str] = None


@dataclass
class IndexUsageStats:
    """Statistics about index usage."""

    index_name: str
    table_name: str
    columns: List[str]
    scans: int = 0
    tuples_read: int = 0
    tuples_fetched: int = 0
    size_bytes: Optional[int] = None
    last_used: Optional[str] = None


class IndexAnalyzer:
    """Analyzes database indexes and provides optimization recommendations."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.dialect = engine.dialect.name
        self.metadata = MetaData()

    def analyze_existing_indexes(self, session: Session) -> List[IndexUsageStats]:
        """Analyze existing indexes and their usage statistics."""
        indexes = []

        try:
            if self.dialect == 'postgresql':
                query = text("""
                    SELECT
                        schemaname,
                        tablename,
                        indexname,
                        idx_scan,
                        idx_tup_read,
                        idx_tup_fetch
                    FROM pg_stat_user_indexes
                    ORDER BY idx_scan DESC;
                """)

                result = session.execute(query)
                for row in result:
                    indexes.append(IndexUsageStats(
                        index_name=row.indexname,
                        table_name=row.tablename,
                        columns=[],  # Would need additional query to get columns
                        scans=row.idx_scan or 0,
                        tuples_read=row.idx_tup_read or 0,
                        tuples_fetched=row.idx_tup_fetch or 0,
                    ))

            elif self.dialect == 'sqlite':
                # Get list of indexes in SQLite
                query = text("SELECT name, tbl_name FROM sqlite_master WHERE type='index'")
                result = session.execute(query)

                for row in result:
                    if not row.name.startswith('sqlite_'):  # Skip system indexes
                        indexes.append(IndexUsageStats(
                            index_name=row.name,
                            table_name=row.tbl_name,
                            columns=[],  # Would need PRAGMA index_info to get columns
                        ))

        except Exception as e:
            logger.error(f"Error analyzing existing indexes: {e}")

        return indexes

    def find_duplicate_indexes(self, session: Session) -> List[Dict[str, Any]]:
        """Find duplicate or redundant indexes."""
        duplicates = []

        try:
            # Reflect database metadata
            self.metadata.reflect(bind=self.engine)

            # Group indexes by table
            table_indexes: Dict[str, List[Index]] = {}

            for table_name, table in self.metadata.tables.items():
                table_indexes[table_name] = list(table.indexes)

            # Find potential duplicates
            for table_name, indexes in table_indexes.items():
                for i, idx1 in enumerate(indexes):
                    for idx2 in indexes[i+1:]:
                        # Check if indexes have the same columns
                        cols1 = set(col.name for col in idx1.columns)
                        cols2 = set(col.name for col in idx2.columns)

                        if cols1 == cols2:
                            duplicates.append({
                                'table': table_name,
                                'index1': idx1.name,
                                'index2': idx2.name,
                                'columns': list(cols1),
                                'type': 'exact_duplicate',
                            })
                        elif cols1.issubset(cols2) or cols2.issubset(cols1):
                            duplicates.append({
                                'table': table_name,
                                'index1': idx1.name,
                                'index2': idx2.name,
                                'columns1': list(cols1),
                                'columns2': list(cols2),
                                'type': 'subset_duplicate',
                            })

        except Exception as e:
            logger.error(f"Error finding duplicate indexes: {e}")

        return duplicates

    def recommend_missing_indexes(self, session: Session) -> List[IndexRecommendation]:
        """Recommend missing indexes based on query patterns and table structure."""
        recommendations = []

        try:
            # Reflect database metadata
            self.metadata.reflect(bind=self.engine)

            for table_name, table in self.metadata.tables.items():
                # Skip system tables
                if table_name.startswith('sqlite_') or table_name.startswith('pg_'):
                    continue

                table_recommendations = self._analyze_table_for_indexes(table)
                recommendations.extend(table_recommendations)

        except Exception as e:
            logger.error(f"Error generating index recommendations: {e}")

        return recommendations

    def _analyze_table_for_indexes(self, table: Table) -> List[IndexRecommendation]:
        """Analyze a specific table for index recommendations."""
        recommendations = []
        table_name = table.name
        existing_indexes = {idx.name: list(idx.columns) for idx in table.indexes}

        # Common patterns for index recommendations
        index_patterns = [
            # Status columns (high priority)
            {
                'patterns': ['status', 'state', 'is_active', 'is_deleted'],
                'priority': 'high',
                'reason': 'Status columns are frequently filtered',
                'benefit': 0.8,
            },
            # Timestamp columns (high priority)
            {
                'patterns': ['created_at', 'updated_at', 'timestamp', 'date'],
                'priority': 'high',
                'reason': 'Timestamp columns used in range queries and sorting',
                'benefit': 0.9,
            },
            # Foreign key columns (medium priority)
            {
                'patterns': ['_id', 'id'],
                'priority': 'medium',
                'reason': 'Foreign key columns used in joins',
                'benefit': 0.7,
            },
            # Name/identifier columns (medium priority)
            {
                'patterns': ['name', 'code', 'key', 'identifier'],
                'priority': 'medium',
                'reason': 'Name columns frequently searched',
                'benefit': 0.6,
            },
        ]

        # Check each column against patterns
        for column in table.columns:
            for pattern_group in index_patterns:
                if any(pattern in column.name.lower() for pattern in pattern_group['patterns']):
                    # Check if index already exists
                    has_index = any(
                        column.name in [col.name for col in idx_cols]
                        for idx_cols in existing_indexes.values()
                    )

                    if not has_index:
                        recommendations.append(IndexRecommendation(
                            table_name=table_name,
                            column_names=[column.name],
                            index_type='btree',
                            priority=pattern_group['priority'],
                            reason=pattern_group['reason'],
                            estimated_benefit=pattern_group['benefit'],
                            creation_cost='low',
                        ))

        # Recommend composite indexes for common query patterns
        composite_recommendations = self._recommend_composite_indexes(table, existing_indexes)
        recommendations.extend(composite_recommendations)

        return recommendations

    def _recommend_composite_indexes(self, table: Table, existing_indexes: Dict[str, List]) -> List[IndexRecommendation]:
        """Recommend composite indexes based on common query patterns."""
        recommendations = []
        table_name = table.name
        columns = [col.name for col in table.columns]

        # Common composite index patterns
        composite_patterns = [
            # Status + timestamp combinations
            {
                'column_patterns': [
                    (['status'], ['created_at', 'updated_at', 'timestamp']),
                    (['state'], ['created_at', 'updated_at', 'timestamp']),
                ],
                'priority': 'high',
                'reason': 'Status filtering with date ordering',
                'benefit': 0.85,
            },
            # Foreign key + status combinations
            {
                'column_patterns': [
                    (['task_id', 'execution_id', 'suite_id'], ['status', 'state']),
                ],
                'priority': 'medium',
                'reason': 'Entity filtering with status',
                'benefit': 0.75,
            },
            # Type + timestamp combinations
            {
                'column_patterns': [
                    (['type', 'metric_type', 'alert_type'], ['created_at', 'measured_at', 'timestamp']),
                ],
                'priority': 'medium',
                'reason': 'Type filtering with time-based queries',
                'benefit': 0.70,
            },
        ]

        for pattern_group in composite_patterns:
            for first_patterns, second_patterns in pattern_group['column_patterns']:
                # Find matching columns
                first_cols = [col for col in columns if any(pattern in col.lower() for pattern in first_patterns)]
                second_cols = [col for col in columns if any(pattern in col.lower() for pattern in second_patterns)]

                # Create recommendations for combinations
                for first_col in first_cols:
                    for second_col in second_cols:
                        composite_cols = [first_col, second_col]

                        # Check if composite index already exists
                        has_composite = any(
                            set(composite_cols).issubset(set(col.name for col in idx_cols))
                            for idx_cols in existing_indexes.values()
                        )

                        if not has_composite:
                            recommendations.append(IndexRecommendation(
                                table_name=table_name,
                                column_names=composite_cols,
                                index_type='btree',
                                priority=pattern_group['priority'],
                                reason=pattern_group['reason'],
                                estimated_benefit=pattern_group['benefit'],
                                creation_cost='medium',
                            ))

        return recommendations

    def analyze_index_size_impact(self, session: Session) -> Dict[str, Any]:
        """Analyze the size impact of existing indexes."""
        analysis = {
            'total_index_size': 0,
            'table_sizes': {},
            'index_overhead': {},
        }

        try:
            if self.dialect == 'postgresql':
                # Get table and index sizes in PostgreSQL
                query = text("""
                    SELECT
                        schemaname,
                        tablename,
                        pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as table_size,
                        pg_size_pretty(pg_indexes_size(schemaname||'.'||tablename)) as index_size,
                        pg_total_relation_size(schemaname||'.'||tablename) as table_size_bytes,
                        pg_indexes_size(schemaname||'.'||tablename) as index_size_bytes
                    FROM pg_tables
                    WHERE schemaname = 'public';
                """)

                result = session.execute(query)
                for row in result:
                    table_key = f"{row.schemaname}.{row.tablename}"
                    analysis['table_sizes'][table_key] = {
                        'table_size': row.table_size,
                        'index_size': row.index_size,
                        'table_size_bytes': row.table_size_bytes,
                        'index_size_bytes': row.index_size_bytes,
                    }
                    analysis['total_index_size'] += row.index_size_bytes or 0

            elif self.dialect == 'sqlite':
                # SQLite doesn't have built-in size functions, but we can estimate
                query = text("SELECT name FROM sqlite_master WHERE type='table'")
                result = session.execute(query)

                for row in result:
                    table_name = row.name
                    # Basic size estimation for SQLite
                    analysis['table_sizes'][table_name] = {
                        'table_size': 'Unknown',
                        'index_size': 'Unknown',
                        'note': 'SQLite size analysis requires file system access',
                    }

        except Exception as e:
            logger.error(f"Error analyzing index size impact: {e}")

        return analysis

    def generate_index_creation_script(self, recommendations: List[IndexRecommendation]) -> str:
        """Generate SQL script to create recommended indexes."""
        script_lines = [
            "-- Index creation script generated by Nova Forge Index Analyzer",
            f"-- Generated on: {logger}",
            "",
        ]

        # Group recommendations by priority
        high_priority = [r for r in recommendations if r.priority == 'high']
        medium_priority = [r for r in recommendations if r.priority == 'medium']
        low_priority = [r for r in recommendations if r.priority == 'low']

        for priority_group, label in [(high_priority, "HIGH PRIORITY"), (medium_priority, "MEDIUM PRIORITY"), (low_priority, "LOW PRIORITY")]:
            if priority_group:
                script_lines.extend([
                    f"-- {label} INDEXES",
                    "--" + "=" * (len(label) + 10),
                    "",
                ])

                for rec in priority_group:
                    # Generate index name
                    index_name = f"idx_{rec.table_name}_{'_'.join(rec.column_names)}"
                    columns_str = ", ".join(rec.column_names)

                    script_lines.extend([
                        f"-- Reason: {rec.reason}",
                        f"-- Estimated benefit: {rec.estimated_benefit:.1%}",
                        f"CREATE INDEX {index_name} ON {rec.table_name} ({columns_str});",
                        "",
                    ])

        return "\n".join(script_lines)

    def validate_index_effectiveness(self, session: Session, table_name: str, index_name: str) -> Dict[str, Any]:
        """Validate the effectiveness of a specific index."""
        validation = {
            'index_name': index_name,
            'table_name': table_name,
            'is_effective': False,
            'usage_stats': {},
            'recommendations': [],
        }

        try:
            if self.dialect == 'postgresql':
                # Check index usage in PostgreSQL
                query = text("""
                    SELECT
                        idx_scan,
                        idx_tup_read,
                        idx_tup_fetch
                    FROM pg_stat_user_indexes
                    WHERE indexrelname = :index_name;
                """)

                result = session.execute(query, {'index_name': index_name})
                row = result.fetchone()

                if row:
                    validation['usage_stats'] = {
                        'scans': row.idx_scan,
                        'tuples_read': row.idx_tup_read,
                        'tuples_fetched': row.idx_tup_fetch,
                    }

                    # Determine effectiveness
                    if row.idx_scan > 0:
                        validation['is_effective'] = True
                    else:
                        validation['recommendations'].append("Index is not being used - consider dropping")

            elif self.dialect == 'sqlite':
                # SQLite doesn't track index usage statistics
                validation['usage_stats'] = {
                    'note': 'SQLite does not provide index usage statistics',
                }
                validation['recommendations'].append("Use EXPLAIN QUERY PLAN to verify index usage")

        except Exception as e:
            logger.error(f"Error validating index effectiveness: {e}")
            validation['error'] = str(e)

        return validation