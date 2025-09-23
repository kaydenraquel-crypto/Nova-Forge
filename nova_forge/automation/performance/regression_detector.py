"""
Performance Regression Detector for Nova Forge

This module provides automated detection of performance regressions by comparing
current performance metrics against historical baselines and identifying
statistically significant performance degradations.
"""

import logging
import asyncio
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
from statistics import mean, median, stdev
import sqlite3

from .baseline_manager import BaselineManager, PerformanceBaseline
from .trend_analyzer import TrendAnalyzer, TrendDirection


class RegressionSeverity(Enum):
    """Severity levels for performance regressions."""
    CRITICAL = "critical"  # > 50% degradation
    HIGH = "high"          # 25-50% degradation
    MEDIUM = "medium"      # 10-25% degradation
    LOW = "low"            # 5-10% degradation
    INFO = "info"          # < 5% degradation


class RegressionType(Enum):
    """Types of performance regressions."""
    RESPONSE_TIME = "response_time"
    THROUGHPUT = "throughput"
    MEMORY_USAGE = "memory_usage"
    CPU_USAGE = "cpu_usage"
    DATABASE_QUERIES = "database_queries"
    RESOURCE_UTILIZATION = "resource_utilization"


@dataclass
class PerformanceMetric:
    """Represents a single performance metric measurement."""
    metric_name: str
    metric_type: RegressionType
    value: float
    unit: str
    timestamp: str
    context: Dict[str, Any]
    build_id: Optional[str] = None
    commit_hash: Optional[str] = None
    branch: Optional[str] = None


@dataclass
class RegressionFinding:
    """Represents a detected performance regression."""
    id: str
    metric_name: str
    regression_type: RegressionType
    severity: RegressionSeverity
    current_value: float
    baseline_value: float
    degradation_percent: float
    statistical_confidence: float
    description: str
    timestamp: str
    context: Dict[str, Any]
    recommendations: List[str]
    trend_data: Optional[Dict[str, Any]] = None


@dataclass
class RegressionReport:
    """Complete performance regression analysis report."""
    id: str
    timestamp: str
    build_id: Optional[str]
    commit_hash: Optional[str]
    branch: Optional[str]
    metrics_analyzed: int
    regressions_found: List[RegressionFinding]
    performance_score: float
    overall_status: str  # "PASS", "WARN", "FAIL"
    summary: Dict[str, Any]


class RegressionDetector:
    """
    Automated performance regression detection system.

    Analyzes current performance metrics against historical baselines
    to identify statistically significant performance degradations.
    """

    def __init__(self, db_path: Optional[str] = None, config: Optional[Dict[str, Any]] = None):
        """Initialize the regression detector."""
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path or "performance_metrics.db"
        self.config = config or self._get_default_config()

        self.baseline_manager = BaselineManager(self.db_path)
        self.trend_analyzer = TrendAnalyzer(self.db_path)

        self._init_database()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration for regression detection."""
        return {
            # Statistical thresholds
            "statistical_confidence_threshold": 0.95,
            "minimum_sample_size": 5,
            "outlier_threshold": 2.0,  # Standard deviations

            # Regression severity thresholds
            "severity_thresholds": {
                "critical": 0.50,  # 50% degradation
                "high": 0.25,      # 25% degradation
                "medium": 0.10,    # 10% degradation
                "low": 0.05        # 5% degradation
            },

            # Analysis settings
            "baseline_lookback_days": 30,
            "trend_analysis_window": 14,
            "enable_trend_analysis": True,
            "enable_statistical_tests": True,

            # Alert thresholds
            "alert_on_severity": ["critical", "high"],
            "max_regressions_before_failure": 3,

            # Metric weights for overall scoring
            "metric_weights": {
                "response_time": 0.3,
                "throughput": 0.25,
                "memory_usage": 0.2,
                "cpu_usage": 0.15,
                "database_queries": 0.1
            }
        }

    def _init_database(self) -> None:
        """Initialize database for storing performance metrics and regression data."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Create performance metrics table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS performance_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_name TEXT NOT NULL,
                    metric_type TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    build_id TEXT,
                    commit_hash TEXT,
                    branch TEXT,
                    context TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create regression findings table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS regression_findings (
                    id TEXT PRIMARY KEY,
                    metric_name TEXT NOT NULL,
                    regression_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    current_value REAL NOT NULL,
                    baseline_value REAL NOT NULL,
                    degradation_percent REAL NOT NULL,
                    statistical_confidence REAL NOT NULL,
                    description TEXT,
                    timestamp TEXT NOT NULL,
                    build_id TEXT,
                    commit_hash TEXT,
                    branch TEXT,
                    context TEXT,
                    recommendations TEXT,
                    trend_data TEXT
                )
            """)

            # Create regression reports table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS regression_reports (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    build_id TEXT,
                    commit_hash TEXT,
                    branch TEXT,
                    metrics_analyzed INTEGER,
                    regressions_count INTEGER,
                    performance_score REAL,
                    overall_status TEXT,
                    summary TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indexes for better query performance
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_name_timestamp ON performance_metrics(metric_name, timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_build_id ON performance_metrics(build_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_findings_severity ON regression_findings(severity)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_timestamp ON regression_reports(timestamp)")

            conn.commit()
            conn.close()

            self.logger.info(f"Initialized performance regression database at {self.db_path}")

        except Exception as e:
            self.logger.error(f"Failed to initialize regression database: {e}")
            raise

    async def analyze_performance_metrics(
        self,
        metrics: List[PerformanceMetric],
        build_id: Optional[str] = None,
        commit_hash: Optional[str] = None,
        branch: Optional[str] = None
    ) -> RegressionReport:
        """
        Analyze performance metrics for regressions.

        Args:
            metrics: List of performance metrics to analyze
            build_id: Optional build identifier
            commit_hash: Optional commit hash
            branch: Optional branch name

        Returns:
            RegressionReport with detected regressions and analysis
        """
        report_id = f"regression_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        self.logger.info(f"Starting performance regression analysis {report_id}")

        try:
            # Store current metrics
            await self._store_metrics(metrics)

            # Detect regressions for each metric
            regressions = []
            for metric in metrics:
                finding = await self._detect_metric_regression(metric, build_id, commit_hash, branch)
                if finding:
                    regressions.append(finding)

            # Calculate overall performance score
            performance_score = self._calculate_performance_score(metrics, regressions)

            # Determine overall status
            overall_status = self._determine_overall_status(regressions)

            # Generate summary
            summary = self._generate_summary(metrics, regressions)

            # Create report
            report = RegressionReport(
                id=report_id,
                timestamp=datetime.utcnow().isoformat(),
                build_id=build_id,
                commit_hash=commit_hash,
                branch=branch,
                metrics_analyzed=len(metrics),
                regressions_found=regressions,
                performance_score=performance_score,
                overall_status=overall_status,
                summary=summary
            )

            # Store report
            await self._store_regression_report(report)

            self.logger.info(
                f"Regression analysis {report_id} completed: "
                f"{len(regressions)} regressions found, score: {performance_score:.2f}"
            )

            return report

        except Exception as e:
            self.logger.error(f"Error during regression analysis: {e}")
            raise

    async def _detect_metric_regression(
        self,
        metric: PerformanceMetric,
        build_id: Optional[str],
        commit_hash: Optional[str],
        branch: Optional[str]
    ) -> Optional[RegressionFinding]:
        """Detect regression for a specific metric."""
        try:
            # Get baseline for this metric
            baseline = await self.baseline_manager.get_baseline(
                metric.metric_name,
                metric.metric_type.value,
                lookback_days=self.config["baseline_lookback_days"]
            )

            if not baseline:
                self.logger.debug(f"No baseline found for metric {metric.metric_name}")
                return None

            # Calculate degradation percentage
            if baseline.value == 0:
                degradation_percent = float('inf') if metric.value > 0 else 0
            else:
                # For metrics where lower is better (response time, memory usage)
                if metric.metric_type in [RegressionType.RESPONSE_TIME, RegressionType.MEMORY_USAGE, RegressionType.CPU_USAGE]:
                    degradation_percent = (metric.value - baseline.value) / baseline.value
                else:
                    # For metrics where higher is better (throughput)
                    degradation_percent = (baseline.value - metric.value) / baseline.value

            # Check if degradation exceeds threshold
            severity = self._calculate_severity(degradation_percent)
            if severity == RegressionSeverity.INFO:
                return None  # No significant regression

            # Calculate statistical confidence
            confidence = await self._calculate_statistical_confidence(metric, baseline)

            # Perform trend analysis if enabled
            trend_data = None
            if self.config["enable_trend_analysis"]:
                trend_data = await self.trend_analyzer.analyze_metric_trend(
                    metric.metric_name,
                    days=self.config["trend_analysis_window"]
                )

            # Generate recommendations
            recommendations = self._generate_recommendations(metric, baseline, degradation_percent, trend_data)

            # Create regression finding
            finding = RegressionFinding(
                id=f"regression_{metric.metric_name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                metric_name=metric.metric_name,
                regression_type=metric.metric_type,
                severity=severity,
                current_value=metric.value,
                baseline_value=baseline.value,
                degradation_percent=degradation_percent,
                statistical_confidence=confidence,
                description=self._generate_regression_description(metric, baseline, degradation_percent),
                timestamp=datetime.utcnow().isoformat(),
                context=metric.context,
                recommendations=recommendations,
                trend_data=trend_data
            )

            # Store finding
            await self._store_regression_finding(finding, build_id, commit_hash, branch)

            return finding

        except Exception as e:
            self.logger.error(f"Error detecting regression for metric {metric.metric_name}: {e}")
            return None

    def _calculate_severity(self, degradation_percent: float) -> RegressionSeverity:
        """Calculate severity based on degradation percentage."""
        abs_degradation = abs(degradation_percent)
        thresholds = self.config["severity_thresholds"]

        if abs_degradation >= thresholds["critical"]:
            return RegressionSeverity.CRITICAL
        elif abs_degradation >= thresholds["high"]:
            return RegressionSeverity.HIGH
        elif abs_degradation >= thresholds["medium"]:
            return RegressionSeverity.MEDIUM
        elif abs_degradation >= thresholds["low"]:
            return RegressionSeverity.LOW
        else:
            return RegressionSeverity.INFO

    async def _calculate_statistical_confidence(
        self,
        metric: PerformanceMetric,
        baseline: PerformanceBaseline
    ) -> float:
        """Calculate statistical confidence for the regression detection."""
        if not self.config["enable_statistical_tests"]:
            return 0.5

        try:
            # Get recent measurements for statistical analysis
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=self.config["baseline_lookback_days"])).isoformat()

            cursor.execute("""
                SELECT value FROM performance_metrics
                WHERE metric_name = ? AND timestamp > ?
                ORDER BY timestamp DESC
                LIMIT 50
            """, (metric.metric_name, cutoff_date))

            historical_values = [row[0] for row in cursor.fetchall()]
            conn.close()

            if len(historical_values) < self.config["minimum_sample_size"]:
                return 0.5  # Low confidence due to insufficient data

            # Calculate statistical measures
            hist_mean = mean(historical_values)
            hist_std = stdev(historical_values) if len(historical_values) > 1 else 0

            if hist_std == 0:
                return 0.5  # Cannot calculate confidence with zero standard deviation

            # Calculate z-score
            z_score = abs(metric.value - hist_mean) / hist_std

            # Convert z-score to confidence level
            # z-score of 1.96 corresponds to 95% confidence
            confidence = min(z_score / 1.96, 1.0)

            return confidence

        except Exception as e:
            self.logger.error(f"Error calculating statistical confidence: {e}")
            return 0.5

    def _generate_recommendations(
        self,
        metric: PerformanceMetric,
        baseline: PerformanceBaseline,
        degradation_percent: float,
        trend_data: Optional[Dict[str, Any]]
    ) -> List[str]:
        """Generate actionable recommendations for addressing the regression."""
        recommendations = []

        # General recommendations based on regression type
        if metric.metric_type == RegressionType.RESPONSE_TIME:
            recommendations.extend([
                "Review recent code changes that might affect response time",
                "Check database query performance and indexing",
                "Analyze API endpoint efficiency and caching strategies",
                "Monitor for increased external service latency"
            ])
        elif metric.metric_type == RegressionType.THROUGHPUT:
            recommendations.extend([
                "Check for resource bottlenecks (CPU, memory, I/O)",
                "Review connection pool configurations",
                "Analyze concurrent request handling capacity",
                "Consider horizontal scaling if load has increased"
            ])
        elif metric.metric_type == RegressionType.MEMORY_USAGE:
            recommendations.extend([
                "Check for memory leaks in recent code changes",
                "Review object lifecycle and garbage collection",
                "Analyze cache sizes and cleanup policies",
                "Monitor for inefficient data structures"
            ])
        elif metric.metric_type == RegressionType.CPU_USAGE:
            recommendations.extend([
                "Profile CPU-intensive code paths",
                "Check for inefficient algorithms or loops",
                "Review background task processing",
                "Monitor for unnecessary computations"
            ])

        # Severity-specific recommendations
        if degradation_percent > 0.5:  # Critical
            recommendations.insert(0, "URGENT: Consider immediate rollback if in production")
            recommendations.append("Escalate to performance engineering team")
        elif degradation_percent > 0.25:  # High
            recommendations.insert(0, "High priority: Schedule immediate investigation")

        # Trend-based recommendations
        if trend_data and trend_data.get("direction") == TrendDirection.DECLINING.value:
            recommendations.append("Trending decline detected - investigate systemic performance issues")

        return recommendations

    def _generate_regression_description(
        self,
        metric: PerformanceMetric,
        baseline: PerformanceBaseline,
        degradation_percent: float
    ) -> str:
        """Generate human-readable description of the regression."""
        direction = "increased" if degradation_percent > 0 else "decreased"
        abs_percent = abs(degradation_percent) * 100

        return (
            f"Performance regression detected: {metric.metric_name} {direction} by "
            f"{abs_percent:.1f}% from baseline ({baseline.value:.2f} {metric.unit} to "
            f"{metric.value:.2f} {metric.unit})"
        )

    def _calculate_performance_score(
        self,
        metrics: List[PerformanceMetric],
        regressions: List[RegressionFinding]
    ) -> float:
        """Calculate overall performance score (0-1, where 1 is best)."""
        if not metrics:
            return 1.0

        # Start with perfect score
        score = 1.0

        # Apply penalties based on regressions
        for regression in regressions:
            # Get weight for this metric type
            weight = self.config["metric_weights"].get(regression.regression_type.value, 0.1)

            # Calculate penalty based on severity and degradation
            severity_penalties = {
                RegressionSeverity.CRITICAL: 0.5,
                RegressionSeverity.HIGH: 0.3,
                RegressionSeverity.MEDIUM: 0.2,
                RegressionSeverity.LOW: 0.1
            }

            penalty = severity_penalties.get(regression.severity, 0.05) * weight
            score -= penalty

        return max(0.0, score)

    def _determine_overall_status(self, regressions: List[RegressionFinding]) -> str:
        """Determine overall status based on regression findings."""
        if not regressions:
            return "PASS"

        # Count regressions by severity
        critical_count = sum(1 for r in regressions if r.severity == RegressionSeverity.CRITICAL)
        high_count = sum(1 for r in regressions if r.severity == RegressionSeverity.HIGH)

        # Determine status
        if critical_count > 0:
            return "FAIL"
        elif high_count > 0 or len(regressions) >= self.config["max_regressions_before_failure"]:
            return "WARN"
        else:
            return "PASS"

    def _generate_summary(
        self,
        metrics: List[PerformanceMetric],
        regressions: List[RegressionFinding]
    ) -> Dict[str, Any]:
        """Generate summary statistics."""
        # Count regressions by severity
        severity_counts = {}
        for severity in RegressionSeverity:
            severity_counts[severity.value] = sum(
                1 for r in regressions if r.severity == severity
            )

        # Count regressions by type
        type_counts = {}
        for reg_type in RegressionType:
            type_counts[reg_type.value] = sum(
                1 for r in regressions if r.regression_type == reg_type
            )

        # Calculate average degradation
        avg_degradation = 0.0
        if regressions:
            avg_degradation = mean([abs(r.degradation_percent) for r in regressions]) * 100

        return {
            "metrics_analyzed": len(metrics),
            "regressions_found": len(regressions),
            "regressions_by_severity": severity_counts,
            "regressions_by_type": type_counts,
            "average_degradation_percent": round(avg_degradation, 2),
            "most_impacted_metrics": [
                r.metric_name for r in sorted(
                    regressions,
                    key=lambda x: abs(x.degradation_percent),
                    reverse=True
                )[:5]
            ]
        }

    async def _store_metrics(self, metrics: List[PerformanceMetric]) -> None:
        """Store performance metrics in database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            for metric in metrics:
                cursor.execute("""
                    INSERT INTO performance_metrics
                    (metric_name, metric_type, value, unit, timestamp, build_id, commit_hash, branch, context)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    metric.metric_name,
                    metric.metric_type.value,
                    metric.value,
                    metric.unit,
                    metric.timestamp,
                    metric.build_id,
                    metric.commit_hash,
                    metric.branch,
                    json.dumps(metric.context)
                ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error storing performance metrics: {e}")

    async def _store_regression_finding(
        self,
        finding: RegressionFinding,
        build_id: Optional[str],
        commit_hash: Optional[str],
        branch: Optional[str]
    ) -> None:
        """Store regression finding in database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO regression_findings
                (id, metric_name, regression_type, severity, current_value, baseline_value,
                 degradation_percent, statistical_confidence, description, timestamp,
                 build_id, commit_hash, branch, context, recommendations, trend_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                finding.id,
                finding.metric_name,
                finding.regression_type.value,
                finding.severity.value,
                finding.current_value,
                finding.baseline_value,
                finding.degradation_percent,
                finding.statistical_confidence,
                finding.description,
                finding.timestamp,
                build_id,
                commit_hash,
                branch,
                json.dumps(finding.context),
                json.dumps(finding.recommendations),
                json.dumps(finding.trend_data) if finding.trend_data else None
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error storing regression finding: {e}")

    async def _store_regression_report(self, report: RegressionReport) -> None:
        """Store regression report in database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO regression_reports
                (id, timestamp, build_id, commit_hash, branch, metrics_analyzed,
                 regressions_count, performance_score, overall_status, summary)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                report.id,
                report.timestamp,
                report.build_id,
                report.commit_hash,
                report.branch,
                report.metrics_analyzed,
                len(report.regressions_found),
                report.performance_score,
                report.overall_status,
                json.dumps(report.summary)
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error storing regression report: {e}")

    async def get_regression_history(
        self,
        days: int = 30,
        metric_name: Optional[str] = None,
        severity: Optional[RegressionSeverity] = None
    ) -> List[RegressionFinding]:
        """Get regression history for analysis."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

            query = """
                SELECT id, metric_name, regression_type, severity, current_value,
                       baseline_value, degradation_percent, statistical_confidence,
                       description, timestamp, context, recommendations, trend_data
                FROM regression_findings
                WHERE timestamp > ?
            """
            params = [cutoff_date]

            if metric_name:
                query += " AND metric_name = ?"
                params.append(metric_name)

            if severity:
                query += " AND severity = ?"
                params.append(severity.value)

            query += " ORDER BY timestamp DESC"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()

            findings = []
            for row in rows:
                finding = RegressionFinding(
                    id=row[0],
                    metric_name=row[1],
                    regression_type=RegressionType(row[2]),
                    severity=RegressionSeverity(row[3]),
                    current_value=row[4],
                    baseline_value=row[5],
                    degradation_percent=row[6],
                    statistical_confidence=row[7],
                    description=row[8],
                    timestamp=row[9],
                    context=json.loads(row[10]) if row[10] else {},
                    recommendations=json.loads(row[11]) if row[11] else [],
                    trend_data=json.loads(row[12]) if row[12] else None
                )
                findings.append(finding)

            return findings

        except Exception as e:
            self.logger.error(f"Error getting regression history: {e}")
            return []

    def export_regression_report(
        self,
        report: RegressionReport,
        output_path: str,
        format: str = "json"
    ) -> None:
        """Export regression report to file."""
        try:
            if format.lower() == "json":
                with open(output_path, 'w') as f:
                    json.dump(asdict(report), f, indent=2, default=str)
            elif format.lower() == "markdown":
                content = self._generate_markdown_report(report)
                with open(output_path, 'w') as f:
                    f.write(content)
            else:
                raise ValueError(f"Unsupported format: {format}")

            self.logger.info(f"Regression report exported to {output_path}")

        except Exception as e:
            self.logger.error(f"Error exporting regression report: {e}")
            raise

    def _generate_markdown_report(self, report: RegressionReport) -> str:
        """Generate Markdown report content."""
        lines = [
            f"# Performance Regression Report: {report.id}",
            "",
            f"**Generated:** {report.timestamp}",
            f"**Performance Score:** {report.performance_score:.2f}/1.0",
            f"**Overall Status:** {report.overall_status}",
            ""
        ]

        if report.build_id:
            lines.append(f"**Build ID:** {report.build_id}")
        if report.commit_hash:
            lines.append(f"**Commit:** {report.commit_hash}")
        if report.branch:
            lines.append(f"**Branch:** {report.branch}")

        lines.extend([
            "",
            "## Summary",
            "",
            f"- **Metrics Analyzed:** {report.metrics_analyzed}",
            f"- **Regressions Found:** {len(report.regressions_found)}",
            ""
        ])

        if report.regressions_found:
            lines.extend([
                "## 🚨 Performance Regressions",
                ""
            ])

            for regression in report.regressions_found:
                severity_emoji = {
                    RegressionSeverity.CRITICAL: "🔴",
                    RegressionSeverity.HIGH: "🟠",
                    RegressionSeverity.MEDIUM: "🟡",
                    RegressionSeverity.LOW: "🔵"
                }.get(regression.severity, "⚪")

                lines.extend([
                    f"### {severity_emoji} {regression.metric_name}",
                    "",
                    f"**{regression.description}**",
                    "",
                    f"- **Severity:** {regression.severity.value.title()}",
                    f"- **Degradation:** {abs(regression.degradation_percent) * 100:.1f}%",
                    f"- **Confidence:** {regression.statistical_confidence:.1%}",
                    "",
                    "**Recommendations:**"
                ])

                for rec in regression.recommendations:
                    lines.append(f"- {rec}")

                lines.append("")

        return '\n'.join(lines)