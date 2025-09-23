"""
Enterprise Security Metrics Collection and Analytics for Nova Forge
Advanced security metrics aggregation, KPI calculation, and business intelligence reporting
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid
from collections import defaultdict, deque
import numpy as np
import pandas as pd
from statistics import mean, median, stdev
import sqlite3
import aiofiles


class MetricType(str, Enum):
    """Security metric type enumeration."""
    VULNERABILITY_COUNT = "vulnerability_count"
    CRITICAL_VULNERABILITIES = "critical_vulnerabilities"
    HIGH_VULNERABILITIES = "high_vulnerabilities"
    SECURITY_DEBT = "security_debt"
    MEAN_TIME_TO_RESOLUTION = "mean_time_to_resolution"
    MEAN_TIME_TO_DETECTION = "mean_time_to_detection"
    COMPLIANCE_SCORE = "compliance_score"
    RISK_SCORE = "risk_score"
    SCANNER_COVERAGE = "scanner_coverage"
    FALSE_POSITIVE_RATE = "false_positive_rate"
    PATCH_DEPLOYMENT_TIME = "patch_deployment_time"
    INCIDENT_RESPONSE_TIME = "incident_response_time"
    SECURITY_TRAINING_COMPLETION = "security_training_completion"
    THREAT_INTELLIGENCE_COVERAGE = "threat_intelligence_coverage"
    ASSET_INVENTORY_ACCURACY = "asset_inventory_accuracy"


class MetricAggregation(str, Enum):
    """Metric aggregation methods."""
    SUM = "sum"
    AVERAGE = "average"
    MIN = "min"
    MAX = "max"
    COUNT = "count"
    PERCENTILE_95 = "percentile_95"
    PERCENTILE_99 = "percentile_99"
    STANDARD_DEVIATION = "std_dev"


@dataclass
class SecurityMetric:
    """Individual security metric data point."""
    metric_id: str
    metric_type: MetricType
    value: float
    timestamp: datetime

    # Context information
    project_id: Optional[str] = None
    component: Optional[str] = None
    team: Optional[str] = None
    environment: Optional[str] = None  # dev, staging, prod

    # Metadata
    tags: Dict[str, str] = field(default_factory=dict)
    labels: List[str] = field(default_factory=list)
    source: str = "unknown"

    # Quality indicators
    confidence: float = 1.0  # 0.0 to 1.0
    accuracy: float = 1.0  # 0.0 to 1.0

    def __post_init__(self):
        if not self.metric_id:
            self.metric_id = str(uuid.uuid4())


@dataclass
class KPITarget:
    """Key Performance Indicator target definition."""
    name: str
    metric_type: MetricType
    target_value: float
    target_direction: str  # "decrease", "increase", "maintain"
    warning_threshold: float
    critical_threshold: float
    measurement_period: str  # "daily", "weekly", "monthly", "quarterly"
    business_impact: str  # "low", "medium", "high", "critical"

    # Target metadata
    description: str = ""
    owner: Optional[str] = None
    review_frequency: str = "monthly"
    last_review_date: Optional[datetime] = None


@dataclass
class SecurityDashboardData:
    """Security dashboard aggregated data."""
    timestamp: datetime
    period: str

    # Core security metrics
    total_vulnerabilities: int = 0
    critical_vulnerabilities: int = 0
    high_vulnerabilities: int = 0
    medium_vulnerabilities: int = 0
    low_vulnerabilities: int = 0

    # Trend indicators
    vulnerability_trend: str = "stable"  # increasing, decreasing, stable
    risk_trend: str = "stable"

    # Time-based metrics
    mean_time_to_resolution_hours: float = 0.0
    mean_time_to_detection_hours: float = 0.0
    mean_time_to_patch_hours: float = 0.0

    # Risk and compliance
    overall_risk_score: float = 0.0
    security_posture_score: float = 0.0
    compliance_score: float = 0.0

    # Coverage metrics
    asset_coverage: float = 0.0
    scanner_coverage: float = 0.0
    policy_coverage: float = 0.0

    # Team performance
    security_debt_hours: float = 0.0
    resolved_issues_count: int = 0
    false_positive_rate: float = 0.0

    # Business impact
    business_risk_exposure: float = 0.0
    estimated_cost_impact: float = 0.0
    productivity_impact_score: float = 0.0


@dataclass
class BenchmarkData:
    """Industry benchmark comparison data."""
    metric_name: str
    our_value: float
    industry_percentile_25: float
    industry_percentile_50: float
    industry_percentile_75: float
    industry_percentile_90: float
    industry_average: float

    # Context
    industry_vertical: str = "technology"
    company_size_category: str = "enterprise"
    geography: str = "global"
    data_source: str = "industry_report"
    benchmark_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SecurityMetricsCollector:
    """
    Enterprise security metrics collection and analytics system.

    Features:
    - Comprehensive security KPI tracking
    - Real-time dashboard data aggregation
    - Trend analysis and forecasting
    - Industry benchmarking
    - Business impact correlation
    - Automated alerting on threshold breaches
    """

    def __init__(
        self,
        database_path: Optional[str] = None,
        redis_manager=None,
        enable_industry_benchmarking: bool = True
    ):
        """Initialize security metrics collector."""
        self.logger = logging.getLogger(__name__)
        self.database_path = database_path or "/tmp/nova_forge_security_metrics.db"
        self.redis_manager = redis_manager
        self.enable_industry_benchmarking = enable_industry_benchmarking

        # Metrics storage
        self.metrics_cache: deque = deque(maxlen=10000)
        self.aggregated_metrics: Dict[str, Dict[str, float]] = defaultdict(dict)

        # KPI definitions
        self.kpi_targets: Dict[str, KPITarget] = {}
        self.dashboard_cache: Optional[SecurityDashboardData] = None

        # Benchmark data
        self.benchmark_data: Dict[str, BenchmarkData] = {}

        # Alert thresholds
        self.alert_handlers: List[Any] = []

        # Initialize system
        asyncio.create_task(self._initialize_system())

    async def _initialize_system(self):
        """Initialize the metrics collection system."""
        try:
            await self._setup_database()
            await self._load_kpi_targets()
            await self._load_benchmark_data()

            # Set up default KPIs
            await self._setup_default_kpis()

            self.logger.info("Security metrics collector initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize metrics collector: {e}")

    async def _setup_database(self):
        """Set up SQLite database for metrics storage."""
        conn = sqlite3.connect(self.database_path)
        cursor = conn.cursor()

        # Metrics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS security_metrics (
                metric_id TEXT PRIMARY KEY,
                metric_type TEXT NOT NULL,
                value REAL NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                project_id TEXT,
                component TEXT,
                team TEXT,
                environment TEXT,
                tags TEXT,
                labels TEXT,
                source TEXT,
                confidence REAL,
                accuracy REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # KPI targets table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS kpi_targets (
                name TEXT PRIMARY KEY,
                metric_type TEXT NOT NULL,
                target_value REAL NOT NULL,
                target_direction TEXT NOT NULL,
                warning_threshold REAL NOT NULL,
                critical_threshold REAL NOT NULL,
                measurement_period TEXT NOT NULL,
                business_impact TEXT NOT NULL,
                description TEXT,
                owner TEXT,
                review_frequency TEXT,
                last_review_date TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Aggregated metrics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS aggregated_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric_type TEXT NOT NULL,
                aggregation_method TEXT NOT NULL,
                value REAL NOT NULL,
                period_start TIMESTAMP NOT NULL,
                period_end TIMESTAMP NOT NULL,
                period_type TEXT NOT NULL,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Benchmark data table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS benchmark_data (
                metric_name TEXT PRIMARY KEY,
                our_value REAL NOT NULL,
                industry_percentile_25 REAL,
                industry_percentile_50 REAL,
                industry_percentile_75 REAL,
                industry_percentile_90 REAL,
                industry_average REAL,
                industry_vertical TEXT,
                company_size_category TEXT,
                geography TEXT,
                data_source TEXT,
                benchmark_date TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_type_timestamp ON security_metrics (metric_type, timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_project ON security_metrics (project_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_aggregated_period ON aggregated_metrics (period_start, period_end)")

        conn.commit()
        conn.close()

        self.logger.info("Security metrics database initialized")

    async def _setup_default_kpis(self):
        """Set up default enterprise security KPIs."""
        default_kpis = [
            KPITarget(
                name="Critical Vulnerabilities",
                metric_type=MetricType.CRITICAL_VULNERABILITIES,
                target_value=0,
                target_direction="decrease",
                warning_threshold=5,
                critical_threshold=10,
                measurement_period="daily",
                business_impact="critical",
                description="Number of critical severity vulnerabilities",
                review_frequency="weekly"
            ),
            KPITarget(
                name="Mean Time to Resolution",
                metric_type=MetricType.MEAN_TIME_TO_RESOLUTION,
                target_value=24,  # hours
                target_direction="decrease",
                warning_threshold=48,
                critical_threshold=72,
                measurement_period="weekly",
                business_impact="high",
                description="Average time to resolve security issues",
                review_frequency="monthly"
            ),
            KPITarget(
                name="Security Debt",
                metric_type=MetricType.SECURITY_DEBT,
                target_value=40,  # hours
                target_direction="decrease",
                warning_threshold=80,
                critical_threshold=120,
                measurement_period="weekly",
                business_impact="medium",
                description="Total security technical debt in hours",
                review_frequency="monthly"
            ),
            KPITarget(
                name="Compliance Score",
                metric_type=MetricType.COMPLIANCE_SCORE,
                target_value=95,  # percentage
                target_direction="increase",
                warning_threshold=85,
                critical_threshold=75,
                measurement_period="monthly",
                business_impact="high",
                description="Overall compliance framework adherence score",
                review_frequency="quarterly"
            ),
            KPITarget(
                name="Scanner Coverage",
                metric_type=MetricType.SCANNER_COVERAGE,
                target_value=95,  # percentage
                target_direction="increase",
                warning_threshold=85,
                critical_threshold=70,
                measurement_period="weekly",
                business_impact="medium",
                description="Percentage of assets covered by security scanning",
                review_frequency="monthly"
            ),
            KPITarget(
                name="False Positive Rate",
                metric_type=MetricType.FALSE_POSITIVE_RATE,
                target_value=5,  # percentage
                target_direction="decrease",
                warning_threshold=15,
                critical_threshold=25,
                measurement_period="monthly",
                business_impact="medium",
                description="Rate of false positive security alerts",
                review_frequency="monthly"
            )
        ]

        for kpi in default_kpis:
            await self.set_kpi_target(kpi)

    async def record_metric(
        self,
        metric_type: MetricType,
        value: float,
        project_id: Optional[str] = None,
        component: Optional[str] = None,
        team: Optional[str] = None,
        environment: Optional[str] = None,
        tags: Optional[Dict[str, str]] = None,
        source: str = "system"
    ) -> str:
        """Record a security metric."""
        try:
            metric = SecurityMetric(
                metric_id="",
                metric_type=metric_type,
                value=value,
                timestamp=datetime.now(timezone.utc),
                project_id=project_id,
                component=component,
                team=team,
                environment=environment,
                tags=tags or {},
                source=source
            )

            # Store in database
            await self._store_metric_in_db(metric)

            # Cache for real-time access
            self.metrics_cache.append(metric)

            # Check thresholds
            await self._check_kpi_thresholds(metric)

            # Update dashboard cache if needed
            await self._update_dashboard_cache()

            self.logger.debug(f"Recorded metric: {metric_type.value} = {value}")
            return metric.metric_id

        except Exception as e:
            self.logger.error(f"Failed to record metric: {e}")
            raise

    async def _store_metric_in_db(self, metric: SecurityMetric):
        """Store metric in database."""
        conn = sqlite3.connect(self.database_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO security_metrics (
                metric_id, metric_type, value, timestamp, project_id,
                component, team, environment, tags, labels, source,
                confidence, accuracy
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            metric.metric_id, metric.metric_type.value, metric.value,
            metric.timestamp.isoformat(), metric.project_id,
            metric.component, metric.team, metric.environment,
            json.dumps(metric.tags), json.dumps(metric.labels),
            metric.source, metric.confidence, metric.accuracy
        ))

        conn.commit()
        conn.close()

    async def get_metrics(
        self,
        metric_type: Optional[MetricType] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        project_id: Optional[str] = None,
        team: Optional[str] = None,
        environment: Optional[str] = None,
        limit: int = 1000
    ) -> List[SecurityMetric]:
        """Retrieve metrics with filtering options."""
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            # Build query
            query = "SELECT * FROM security_metrics WHERE 1=1"
            params = []

            if metric_type:
                query += " AND metric_type = ?"
                params.append(metric_type.value)

            if start_time:
                query += " AND timestamp >= ?"
                params.append(start_time.isoformat())

            if end_time:
                query += " AND timestamp <= ?"
                params.append(end_time.isoformat())

            if project_id:
                query += " AND project_id = ?"
                params.append(project_id)

            if team:
                query += " AND team = ?"
                params.append(team)

            if environment:
                query += " AND environment = ?"
                params.append(environment)

            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)

            cursor.execute(query, params)
            rows = cursor.fetchall()

            metrics = []
            for row in rows:
                metric = self._row_to_metric(row)
                metrics.append(metric)

            conn.close()
            return metrics

        except Exception as e:
            self.logger.error(f"Failed to get metrics: {e}")
            return []

    def _row_to_metric(self, row) -> SecurityMetric:
        """Convert database row to SecurityMetric object."""
        return SecurityMetric(
            metric_id=row[0],
            metric_type=MetricType(row[1]),
            value=row[2],
            timestamp=datetime.fromisoformat(row[3]),
            project_id=row[4],
            component=row[5],
            team=row[6],
            environment=row[7],
            tags=json.loads(row[8]) if row[8] else {},
            labels=json.loads(row[9]) if row[9] else [],
            source=row[10] or "unknown",
            confidence=row[11] or 1.0,
            accuracy=row[12] or 1.0
        )

    async def aggregate_metrics(
        self,
        metric_type: MetricType,
        aggregation: MetricAggregation,
        period_start: datetime,
        period_end: datetime,
        group_by: Optional[List[str]] = None
    ) -> Dict[str, float]:
        """Aggregate metrics for a given period."""
        try:
            metrics = await self.get_metrics(
                metric_type=metric_type,
                start_time=period_start,
                end_time=period_end,
                limit=10000
            )

            if not metrics:
                return {}

            # Group metrics if specified
            if group_by:
                grouped_metrics = defaultdict(list)
                for metric in metrics:
                    group_key = self._build_group_key(metric, group_by)
                    grouped_metrics[group_key].append(metric.value)
            else:
                grouped_metrics = {"overall": [metric.value for metric in metrics]}

            # Apply aggregation
            results = {}
            for group, values in grouped_metrics.items():
                if aggregation == MetricAggregation.SUM:
                    results[group] = sum(values)
                elif aggregation == MetricAggregation.AVERAGE:
                    results[group] = mean(values)
                elif aggregation == MetricAggregation.MIN:
                    results[group] = min(values)
                elif aggregation == MetricAggregation.MAX:
                    results[group] = max(values)
                elif aggregation == MetricAggregation.COUNT:
                    results[group] = len(values)
                elif aggregation == MetricAggregation.PERCENTILE_95:
                    results[group] = np.percentile(values, 95)
                elif aggregation == MetricAggregation.PERCENTILE_99:
                    results[group] = np.percentile(values, 99)
                elif aggregation == MetricAggregation.STANDARD_DEVIATION:
                    results[group] = stdev(values) if len(values) > 1 else 0.0

            # Store aggregated results
            await self._store_aggregated_metrics(
                metric_type, aggregation, results, period_start, period_end
            )

            return results

        except Exception as e:
            self.logger.error(f"Failed to aggregate metrics: {e}")
            return {}

    def _build_group_key(self, metric: SecurityMetric, group_by: List[str]) -> str:
        """Build grouping key for metric."""
        key_parts = []
        for field in group_by:
            value = getattr(metric, field, "unknown")
            key_parts.append(f"{field}:{value}")
        return "|".join(key_parts)

    async def _store_aggregated_metrics(
        self,
        metric_type: MetricType,
        aggregation: MetricAggregation,
        results: Dict[str, float],
        period_start: datetime,
        period_end: datetime
    ):
        """Store aggregated metrics in database."""
        conn = sqlite3.connect(self.database_path)
        cursor = conn.cursor()

        for group, value in results.items():
            cursor.execute("""
                INSERT INTO aggregated_metrics (
                    metric_type, aggregation_method, value, period_start,
                    period_end, period_type, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                metric_type.value, aggregation.value, value,
                period_start.isoformat(), period_end.isoformat(),
                "custom", json.dumps({"group": group})
            ))

        conn.commit()
        conn.close()

    async def calculate_kpi_status(self, kpi_name: str) -> Dict[str, Any]:
        """Calculate current status of a KPI."""
        try:
            if kpi_name not in self.kpi_targets:
                return {"error": f"KPI '{kpi_name}' not found"}

            kpi = self.kpi_targets[kpi_name]

            # Get current metric value
            current_time = datetime.now(timezone.utc)

            # Determine period for calculation
            if kpi.measurement_period == "daily":
                start_time = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
            elif kpi.measurement_period == "weekly":
                start_time = current_time - timedelta(days=7)
            elif kpi.measurement_period == "monthly":
                start_time = current_time - timedelta(days=30)
            else:
                start_time = current_time - timedelta(days=1)

            # Aggregate metrics for the period
            aggregated = await self.aggregate_metrics(
                metric_type=kpi.metric_type,
                aggregation=MetricAggregation.AVERAGE,
                period_start=start_time,
                period_end=current_time
            )

            current_value = aggregated.get("overall", 0.0)

            # Determine status
            status = "unknown"
            if kpi.target_direction == "decrease":
                if current_value <= kpi.target_value:
                    status = "target_met"
                elif current_value <= kpi.warning_threshold:
                    status = "warning"
                else:
                    status = "critical"
            else:  # increase or maintain
                if current_value >= kpi.target_value:
                    status = "target_met"
                elif current_value >= kpi.warning_threshold:
                    status = "warning"
                else:
                    status = "critical"

            # Calculate percentage to target
            if kpi.target_value != 0:
                percentage_to_target = (current_value / kpi.target_value) * 100
            else:
                percentage_to_target = 100 if current_value == 0 else 0

            return {
                "kpi_name": kpi_name,
                "current_value": current_value,
                "target_value": kpi.target_value,
                "status": status,
                "percentage_to_target": percentage_to_target,
                "measurement_period": kpi.measurement_period,
                "last_calculated": current_time.isoformat(),
                "trend": await self._calculate_trend(kpi.metric_type, start_time, current_time)
            }

        except Exception as e:
            self.logger.error(f"Failed to calculate KPI status for {kpi_name}: {e}")
            return {"error": str(e)}

    async def _calculate_trend(
        self,
        metric_type: MetricType,
        start_time: datetime,
        end_time: datetime
    ) -> str:
        """Calculate trend for a metric over time."""
        try:
            # Get metrics for trend calculation
            metrics = await self.get_metrics(
                metric_type=metric_type,
                start_time=start_time,
                end_time=end_time,
                limit=1000
            )

            if len(metrics) < 2:
                return "insufficient_data"

            # Sort by timestamp
            metrics.sort(key=lambda x: x.timestamp)

            # Calculate trend using linear regression
            values = [m.value for m in metrics]
            x = np.arange(len(values))
            y = np.array(values)

            slope, _ = np.polyfit(x, y, 1)

            if slope > 0.1:
                return "increasing"
            elif slope < -0.1:
                return "decreasing"
            else:
                return "stable"

        except Exception as e:
            self.logger.debug(f"Failed to calculate trend: {e}")
            return "unknown"

    async def generate_dashboard_data(self, period_hours: int = 24) -> SecurityDashboardData:
        """Generate comprehensive dashboard data."""
        try:
            current_time = datetime.now(timezone.utc)
            start_time = current_time - timedelta(hours=period_hours)

            dashboard = SecurityDashboardData(
                timestamp=current_time,
                period=f"{period_hours}h"
            )

            # Get vulnerability counts
            vuln_metrics = await self.get_metrics(
                metric_type=MetricType.VULNERABILITY_COUNT,
                start_time=start_time,
                end_time=current_time
            )

            if vuln_metrics:
                dashboard.total_vulnerabilities = int(vuln_metrics[-1].value)

            # Get critical vulnerabilities
            critical_metrics = await self.get_metrics(
                metric_type=MetricType.CRITICAL_VULNERABILITIES,
                start_time=start_time,
                end_time=current_time
            )

            if critical_metrics:
                dashboard.critical_vulnerabilities = int(critical_metrics[-1].value)

            # Calculate time-based metrics
            mttr_metrics = await self.get_metrics(
                metric_type=MetricType.MEAN_TIME_TO_RESOLUTION,
                start_time=start_time,
                end_time=current_time
            )

            if mttr_metrics:
                dashboard.mean_time_to_resolution_hours = mttr_metrics[-1].value

            # Get risk score
            risk_metrics = await self.get_metrics(
                metric_type=MetricType.RISK_SCORE,
                start_time=start_time,
                end_time=current_time
            )

            if risk_metrics:
                dashboard.overall_risk_score = risk_metrics[-1].value

            # Get compliance score
            compliance_metrics = await self.get_metrics(
                metric_type=MetricType.COMPLIANCE_SCORE,
                start_time=start_time,
                end_time=current_time
            )

            if compliance_metrics:
                dashboard.compliance_score = compliance_metrics[-1].value

            # Calculate trends
            dashboard.vulnerability_trend = await self._calculate_trend(
                MetricType.VULNERABILITY_COUNT, start_time, current_time
            )
            dashboard.risk_trend = await self._calculate_trend(
                MetricType.RISK_SCORE, start_time, current_time
            )

            # Cache dashboard data
            self.dashboard_cache = dashboard

            return dashboard

        except Exception as e:
            self.logger.error(f"Failed to generate dashboard data: {e}")
            return SecurityDashboardData(
                timestamp=datetime.now(timezone.utc),
                period=f"{period_hours}h"
            )

    async def set_kpi_target(self, kpi: KPITarget):
        """Set or update a KPI target."""
        try:
            self.kpi_targets[kpi.name] = kpi

            # Store in database
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO kpi_targets (
                    name, metric_type, target_value, target_direction,
                    warning_threshold, critical_threshold, measurement_period,
                    business_impact, description, owner, review_frequency,
                    last_review_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                kpi.name, kpi.metric_type.value, kpi.target_value,
                kpi.target_direction, kpi.warning_threshold,
                kpi.critical_threshold, kpi.measurement_period,
                kpi.business_impact, kpi.description, kpi.owner,
                kpi.review_frequency,
                kpi.last_review_date.isoformat() if kpi.last_review_date else None
            ))

            conn.commit()
            conn.close()

            self.logger.info(f"Set KPI target: {kpi.name}")

        except Exception as e:
            self.logger.error(f"Failed to set KPI target: {e}")

    async def _load_kpi_targets(self):
        """Load KPI targets from database."""
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM kpi_targets")
            rows = cursor.fetchall()

            for row in rows:
                kpi = KPITarget(
                    name=row[0],
                    metric_type=MetricType(row[1]),
                    target_value=row[2],
                    target_direction=row[3],
                    warning_threshold=row[4],
                    critical_threshold=row[5],
                    measurement_period=row[6],
                    business_impact=row[7],
                    description=row[8] or "",
                    owner=row[9],
                    review_frequency=row[10] or "monthly",
                    last_review_date=datetime.fromisoformat(row[11]) if row[11] else None
                )
                self.kpi_targets[kpi.name] = kpi

            conn.close()
            self.logger.info(f"Loaded {len(self.kpi_targets)} KPI targets")

        except Exception as e:
            self.logger.debug(f"No existing KPI targets found: {e}")

    async def _load_benchmark_data(self):
        """Load industry benchmark data."""
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM benchmark_data")
            rows = cursor.fetchall()

            for row in rows:
                benchmark = BenchmarkData(
                    metric_name=row[0],
                    our_value=row[1],
                    industry_percentile_25=row[2],
                    industry_percentile_50=row[3],
                    industry_percentile_75=row[4],
                    industry_percentile_90=row[5],
                    industry_average=row[6],
                    industry_vertical=row[7] or "technology",
                    company_size_category=row[8] or "enterprise",
                    geography=row[9] or "global",
                    data_source=row[10] or "unknown",
                    benchmark_date=datetime.fromisoformat(row[11]) if row[11] else datetime.now(timezone.utc)
                )
                self.benchmark_data[benchmark.metric_name] = benchmark

            conn.close()
            self.logger.info(f"Loaded {len(self.benchmark_data)} benchmark entries")

        except Exception as e:
            self.logger.debug(f"No existing benchmark data found: {e}")

    async def _check_kpi_thresholds(self, metric: SecurityMetric):
        """Check if metric violates KPI thresholds."""
        for kpi_name, kpi in self.kpi_targets.items():
            if kpi.metric_type == metric.metric_type:
                # Check thresholds
                threshold_violated = False
                severity = "info"

                if kpi.target_direction == "decrease":
                    if metric.value > kpi.critical_threshold:
                        threshold_violated = True
                        severity = "critical"
                    elif metric.value > kpi.warning_threshold:
                        threshold_violated = True
                        severity = "warning"
                else:  # increase or maintain
                    if metric.value < kpi.critical_threshold:
                        threshold_violated = True
                        severity = "critical"
                    elif metric.value < kpi.warning_threshold:
                        threshold_violated = True
                        severity = "warning"

                if threshold_violated:
                    await self._send_threshold_alert(kpi, metric, severity)

    async def _send_threshold_alert(
        self,
        kpi: KPITarget,
        metric: SecurityMetric,
        severity: str
    ):
        """Send alert for KPI threshold violation."""
        alert_data = {
            "type": "kpi_threshold_violation",
            "kpi_name": kpi.name,
            "metric_type": metric.metric_type.value,
            "current_value": metric.value,
            "target_value": kpi.target_value,
            "severity": severity,
            "timestamp": metric.timestamp.isoformat(),
            "business_impact": kpi.business_impact
        }

        for handler in self.alert_handlers:
            try:
                await handler(alert_data)
            except Exception as e:
                self.logger.error(f"Alert handler failed: {e}")

    async def _update_dashboard_cache(self):
        """Update dashboard cache periodically."""
        # This would be called periodically to refresh dashboard data
        pass

    def add_alert_handler(self, handler):
        """Add an alert handler for threshold violations."""
        self.alert_handlers.append(handler)

    async def export_metrics(
        self,
        format_type: str = "json",
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> str:
        """Export metrics in specified format."""
        try:
            metrics = await self.get_metrics(
                start_time=start_time,
                end_time=end_time,
                limit=10000
            )

            if format_type == "json":
                return json.dumps([asdict(metric) for metric in metrics], indent=2, default=str)

            elif format_type == "csv":
                data = []
                for metric in metrics:
                    data.append({
                        "Metric ID": metric.metric_id,
                        "Type": metric.metric_type.value,
                        "Value": metric.value,
                        "Timestamp": metric.timestamp.isoformat(),
                        "Project": metric.project_id,
                        "Component": metric.component,
                        "Team": metric.team,
                        "Environment": metric.environment,
                        "Source": metric.source
                    })

                df = pd.DataFrame(data)
                return df.to_csv(index=False)

            else:
                raise ValueError(f"Unsupported export format: {format_type}")

        except Exception as e:
            self.logger.error(f"Failed to export metrics: {e}")
            return ""


# Example usage and CLI interface
async def main():
    """Main CLI interface for security metrics collector."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Security Metrics Collector")
    parser.add_argument("command", choices=["record", "dashboard", "kpi", "export", "trends"])
    parser.add_argument("--metric-type", help="Metric type")
    parser.add_argument("--value", type=float, help="Metric value")
    parser.add_argument("--project-id", help="Project ID")
    parser.add_argument("--team", help="Team name")
    parser.add_argument("--environment", help="Environment")
    parser.add_argument("--kpi-name", help="KPI name for status check")
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    parser.add_argument("--hours", type=int, default=24, help="Time period in hours")
    parser.add_argument("--database", help="Database file path")

    args = parser.parse_args()

    # Initialize collector
    collector = SecurityMetricsCollector(database_path=args.database)

    if args.command == "record":
        if not args.metric_type or args.value is None:
            print("Metric type and value are required for recording")
            return

        metric_id = await collector.record_metric(
            metric_type=MetricType(args.metric_type),
            value=args.value,
            project_id=args.project_id,
            team=args.team,
            environment=args.environment
        )
        print(f"Recorded metric: {metric_id}")

    elif args.command == "dashboard":
        dashboard = await collector.generate_dashboard_data(args.hours)
        print(json.dumps(asdict(dashboard), indent=2, default=str))

    elif args.command == "kpi":
        if not args.kpi_name:
            # List all KPIs
            for kpi_name in collector.kpi_targets.keys():
                status = await collector.calculate_kpi_status(kpi_name)
                print(f"{kpi_name}: {status.get('status', 'unknown')}")
        else:
            status = await collector.calculate_kpi_status(args.kpi_name)
            print(json.dumps(status, indent=2, default=str))

    elif args.command == "export":
        start_time = datetime.now(timezone.utc) - timedelta(hours=args.hours)
        exported_data = await collector.export_metrics(
            format_type=args.format,
            start_time=start_time
        )
        print(exported_data)


if __name__ == "__main__":
    asyncio.run(main())