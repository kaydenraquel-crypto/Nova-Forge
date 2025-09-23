"""Performance Reporting Suite for Nova Forge.

This module provides comprehensive performance reporting with automated
analysis, visualization, and trend detection for load testing results.
"""

from __future__ import annotations

import json
import logging
import statistics
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import uuid4

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
import pandas as pd

# Import our benchmark result types
from ..benchmarks.latency_benchmark import LatencyBenchmarkResult, LatencyBaseline
from ..benchmarks.throughput_benchmark import ThroughputResult, ThroughputBaseline
from ..benchmarks.resource_usage_benchmark import ResourceBenchmarkResult, ResourceBaseline
from ..load_tests.api_load_test import LoadTestResult


@dataclass
class PerformanceMetrics:
    """Aggregated performance metrics across all test types."""

    test_suite: str
    timestamp: datetime

    # Latency metrics
    mean_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0

    # Throughput metrics
    peak_rps: float = 0.0
    sustained_rps: float = 0.0

    # Resource metrics
    peak_cpu_percent: float = 0.0
    peak_memory_percent: float = 0.0

    # Quality metrics
    overall_success_rate: float = 1.0
    error_rate: float = 0.0

    # Test metadata
    test_count: int = 0
    failed_tests: int = 0
    test_duration_seconds: float = 0.0


@dataclass
class PerformanceTrend:
    """Performance trend analysis over time."""

    metric_name: str
    time_period: str  # "daily", "weekly", "monthly"
    trend_direction: str  # "improving", "degrading", "stable"
    trend_percentage: float  # Percentage change
    confidence_level: float  # 0-1 confidence in trend
    data_points: List[Tuple[datetime, float]] = field(default_factory=list)
    anomalies: List[Tuple[datetime, float, str]] = field(default_factory=list)


@dataclass
class PerformanceAlert:
    """Performance alert for threshold violations."""

    alert_id: str
    severity: str  # "info", "warning", "critical"
    metric: str
    threshold: float
    actual_value: float
    test_name: str
    timestamp: datetime
    message: str
    resolved: bool = False


@dataclass
class PerformanceReport:
    """Comprehensive performance report."""

    report_id: str
    generated_at: datetime
    time_period: Tuple[datetime, datetime]

    # Summary metrics
    summary_metrics: PerformanceMetrics

    # Detailed results by test type
    latency_results: List[LatencyBenchmarkResult] = field(default_factory=list)
    throughput_results: List[ThroughputResult] = field(default_factory=list)
    resource_results: List[ResourceBenchmarkResult] = field(default_factory=list)
    load_test_results: List[LoadTestResult] = field(default_factory=list)

    # Analysis
    trends: List[PerformanceTrend] = field(default_factory=list)
    alerts: List[PerformanceAlert] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    # Comparison with baselines
    baseline_comparisons: Dict[str, Dict[str, float]] = field(default_factory=dict)
    regressions_detected: List[str] = field(default_factory=list)
    improvements_detected: List[str] = field(default_factory=list)

    # Report metadata
    report_format: str = "html"
    charts_generated: List[str] = field(default_factory=list)


class PerformanceReporter:
    """Comprehensive performance reporting and analysis framework."""

    def __init__(
        self,
        reports_dir: Path = Path("performance_reports"),
        data_dir: Path = Path("performance_data"),
        logger: Optional[logging.Logger] = None
    ):
        """Initialize performance reporter."""
        self.reports_dir = Path(reports_dir)
        self.data_dir = Path(data_dir)
        self.logger = logger or logging.getLogger("nova_forge.performance_report")

        # Create directories
        self.reports_dir.mkdir(exist_ok=True)
        self.data_dir.mkdir(exist_ok=True)

        # Performance thresholds
        self.thresholds = {
            "latency_p95_ms": 2000.0,
            "latency_p99_ms": 5000.0,
            "throughput_rps": 50.0,
            "cpu_percent": 80.0,
            "memory_percent": 75.0,
            "error_rate": 0.05,
            "success_rate": 0.95,
        }

        # Historical data storage
        self.historical_data: List[PerformanceMetrics] = []
        self._load_historical_data()

    def _load_historical_data(self) -> None:
        """Load historical performance data."""
        history_file = self.data_dir / "performance_history.json"

        if history_file.exists():
            try:
                with open(history_file, 'r') as f:
                    data = json.load(f)

                for entry in data:
                    metrics = PerformanceMetrics(
                        test_suite=entry["test_suite"],
                        timestamp=datetime.fromisoformat(entry["timestamp"]),
                        mean_latency_ms=entry.get("mean_latency_ms", 0.0),
                        p95_latency_ms=entry.get("p95_latency_ms", 0.0),
                        p99_latency_ms=entry.get("p99_latency_ms", 0.0),
                        peak_rps=entry.get("peak_rps", 0.0),
                        sustained_rps=entry.get("sustained_rps", 0.0),
                        peak_cpu_percent=entry.get("peak_cpu_percent", 0.0),
                        peak_memory_percent=entry.get("peak_memory_percent", 0.0),
                        overall_success_rate=entry.get("overall_success_rate", 1.0),
                        error_rate=entry.get("error_rate", 0.0),
                        test_count=entry.get("test_count", 0),
                        failed_tests=entry.get("failed_tests", 0),
                        test_duration_seconds=entry.get("test_duration_seconds", 0.0)
                    )
                    self.historical_data.append(metrics)

                self.logger.info("Loaded %d historical data points", len(self.historical_data))

            except Exception as e:
                self.logger.warning("Failed to load historical data: %s", e)

    def _save_historical_data(self) -> None:
        """Save historical performance data."""
        history_file = self.data_dir / "performance_history.json"

        try:
            data = []
            for metrics in self.historical_data:
                entry = asdict(metrics)
                entry["timestamp"] = metrics.timestamp.isoformat()
                data.append(entry)

            with open(history_file, 'w') as f:
                json.dump(data, f, indent=2)

            self.logger.info("Saved %d historical data points", len(data))

        except Exception as e:
            self.logger.error("Failed to save historical data: %s", e)

    def generate_comprehensive_report(
        self,
        latency_results: Optional[List[LatencyBenchmarkResult]] = None,
        throughput_results: Optional[List[ThroughputResult]] = None,
        resource_results: Optional[List[ResourceBenchmarkResult]] = None,
        load_test_results: Optional[List[LoadTestResult]] = None,
        time_period: Optional[Tuple[datetime, datetime]] = None,
        report_format: str = "html"
    ) -> PerformanceReport:
        """Generate comprehensive performance report."""

        report_id = str(uuid4())
        generated_at = datetime.now(timezone.utc)

        if time_period is None:
            # Default to last 24 hours
            end_time = generated_at
            start_time = end_time - timedelta(hours=24)
            time_period = (start_time, end_time)

        self.logger.info("Generating comprehensive performance report for period %s to %s",
                        time_period[0].strftime("%Y-%m-%d %H:%M"),
                        time_period[1].strftime("%Y-%m-%d %H:%M"))

        # Create report
        report = PerformanceReport(
            report_id=report_id,
            generated_at=generated_at,
            time_period=time_period,
            summary_metrics=PerformanceMetrics(
                test_suite="comprehensive",
                timestamp=generated_at
            ),
            latency_results=latency_results or [],
            throughput_results=throughput_results or [],
            resource_results=resource_results or [],
            load_test_results=load_test_results or [],
            report_format=report_format
        )

        # Analyze results
        self._analyze_performance_results(report)

        # Generate trends
        self._analyze_performance_trends(report)

        # Check for alerts
        self._check_performance_alerts(report)

        # Generate recommendations
        self._generate_recommendations(report)

        # Generate visualizations
        if report_format in ["html", "pdf"]:
            self._generate_charts(report)

        # Save report
        self._save_report(report)

        # Update historical data
        self._update_historical_data(report.summary_metrics)

        self.logger.info("Generated performance report: %s", report_id)

        return report

    def _analyze_performance_results(self, report: PerformanceReport) -> None:
        """Analyze performance results and calculate summary metrics."""

        summary = report.summary_metrics

        # Analyze latency results
        if report.latency_results:
            latency_means = [r.mean_latency_ms for r in report.latency_results if r.sample_size > 0]
            latency_p95s = [r.p95_latency_ms for r in report.latency_results if r.sample_size > 0]
            latency_p99s = [r.p99_latency_ms for r in report.latency_results if r.sample_size > 0]

            if latency_means:
                summary.mean_latency_ms = statistics.mean(latency_means)
            if latency_p95s:
                summary.p95_latency_ms = statistics.mean(latency_p95s)
            if latency_p99s:
                summary.p99_latency_ms = statistics.mean(latency_p99s)

        # Analyze throughput results
        if report.throughput_results:
            peak_rps_values = [r.peak_rps for r in report.throughput_results]
            sustained_rps_values = [r.sustained_rps for r in report.throughput_results if r.sustained_rps > 0]

            if peak_rps_values:
                summary.peak_rps = max(peak_rps_values)
            if sustained_rps_values:
                summary.sustained_rps = statistics.mean(sustained_rps_values)

        # Analyze resource results
        if report.resource_results:
            cpu_peaks = [r.peak_cpu_percent for r in report.resource_results]
            memory_peaks = [r.peak_memory_percent for r in report.resource_results]

            if cpu_peaks:
                summary.peak_cpu_percent = max(cpu_peaks)
            if memory_peaks:
                summary.peak_memory_percent = max(memory_peaks)

        # Analyze load test results
        if report.load_test_results:
            success_rates = [
                r.successful_requests / max(r.total_requests, 1)
                for r in report.load_test_results
            ]
            error_rates = [
                r.failed_requests / max(r.total_requests, 1)
                for r in report.load_test_results
            ]

            if success_rates:
                summary.overall_success_rate = statistics.mean(success_rates)
            if error_rates:
                summary.error_rate = statistics.mean(error_rates)

        # Calculate test metadata
        all_results = (report.latency_results + report.throughput_results +
                      report.resource_results + report.load_test_results)
        summary.test_count = len(all_results)

        # Count failed tests (simplified logic)
        failed_count = 0
        for result in report.latency_results:
            if hasattr(result, 'regression_detected') and result.regression_detected:
                failed_count += 1
        for result in report.throughput_results:
            if hasattr(result, 'capacity_regression') and result.capacity_regression:
                failed_count += 1
        for result in report.resource_results:
            if hasattr(result, 'resource_regression') and result.resource_regression:
                failed_count += 1
        for result in report.load_test_results:
            if hasattr(result, 'passed') and not result.passed:
                failed_count += 1

        summary.failed_tests = failed_count

    def _analyze_performance_trends(self, report: PerformanceReport) -> None:
        """Analyze performance trends over time."""

        if len(self.historical_data) < 5:  # Need at least 5 data points
            return

        # Sort historical data by timestamp
        historical_sorted = sorted(self.historical_data, key=lambda x: x.timestamp)

        # Analyze key metrics trends
        metrics_to_analyze = [
            ("mean_latency_ms", "improving"),
            ("p95_latency_ms", "improving"),
            ("peak_rps", "degrading"),
            ("peak_cpu_percent", "improving"),
            ("peak_memory_percent", "improving"),
            ("overall_success_rate", "degrading"),
        ]

        for metric_name, improvement_direction in metrics_to_analyze:
            trend = self._calculate_trend(historical_sorted, metric_name, improvement_direction)
            if trend:
                report.trends.append(trend)

    def _calculate_trend(
        self,
        historical_data: List[PerformanceMetrics],
        metric_name: str,
        improvement_direction: str
    ) -> Optional[PerformanceTrend]:
        """Calculate trend for a specific metric."""

        try:
            # Extract values for the metric
            values = []
            timestamps = []

            for data_point in historical_data[-30:]:  # Last 30 data points
                value = getattr(data_point, metric_name, 0)
                if value > 0:  # Skip zero values
                    values.append(value)
                    timestamps.append(data_point.timestamp)

            if len(values) < 3:
                return None

            # Calculate trend using linear regression (simplified)
            n = len(values)
            x_values = list(range(n))

            # Calculate slope
            sum_x = sum(x_values)
            sum_y = sum(values)
            sum_xy = sum(x * y for x, y in zip(x_values, values))
            sum_x2 = sum(x * x for x in x_values)

            slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)

            # Calculate percentage change
            if values[0] != 0:
                percentage_change = ((values[-1] - values[0]) / values[0]) * 100
            else:
                percentage_change = 0

            # Determine trend direction
            if abs(percentage_change) < 5:  # Less than 5% change
                trend_direction = "stable"
            elif improvement_direction == "improving":
                # For metrics where lower is better (latency, CPU, memory)
                trend_direction = "improving" if percentage_change < 0 else "degrading"
            else:
                # For metrics where higher is better (RPS, success rate)
                trend_direction = "improving" if percentage_change > 0 else "degrading"

            # Calculate confidence (simplified)
            variance = statistics.variance(values) if len(values) > 1 else 0
            confidence = max(0.1, min(1.0, 1.0 - (variance / (statistics.mean(values) ** 2))))

            # Data points for visualization
            data_points = list(zip(timestamps, values))

            return PerformanceTrend(
                metric_name=metric_name,
                time_period="recent",
                trend_direction=trend_direction,
                trend_percentage=percentage_change,
                confidence_level=confidence,
                data_points=data_points
            )

        except Exception as e:
            self.logger.error("Failed to calculate trend for %s: %s", metric_name, e)
            return None

    def _check_performance_alerts(self, report: PerformanceReport) -> None:
        """Check for performance threshold violations."""

        summary = report.summary_metrics
        alerts = []

        # Check latency thresholds
        if summary.p95_latency_ms > self.thresholds["latency_p95_ms"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="warning",
                metric="p95_latency_ms",
                threshold=self.thresholds["latency_p95_ms"],
                actual_value=summary.p95_latency_ms,
                test_name="latency_benchmark",
                timestamp=report.generated_at,
                message=f"P95 latency ({summary.p95_latency_ms:.1f}ms) exceeds threshold ({self.thresholds['latency_p95_ms']:.1f}ms)"
            ))

        if summary.p99_latency_ms > self.thresholds["latency_p99_ms"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="critical",
                metric="p99_latency_ms",
                threshold=self.thresholds["latency_p99_ms"],
                actual_value=summary.p99_latency_ms,
                test_name="latency_benchmark",
                timestamp=report.generated_at,
                message=f"P99 latency ({summary.p99_latency_ms:.1f}ms) exceeds critical threshold ({self.thresholds['latency_p99_ms']:.1f}ms)"
            ))

        # Check throughput thresholds
        if summary.sustained_rps < self.thresholds["throughput_rps"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="warning",
                metric="sustained_rps",
                threshold=self.thresholds["throughput_rps"],
                actual_value=summary.sustained_rps,
                test_name="throughput_benchmark",
                timestamp=report.generated_at,
                message=f"Sustained throughput ({summary.sustained_rps:.1f} RPS) below threshold ({self.thresholds['throughput_rps']:.1f} RPS)"
            ))

        # Check resource thresholds
        if summary.peak_cpu_percent > self.thresholds["cpu_percent"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="warning",
                metric="peak_cpu_percent",
                threshold=self.thresholds["cpu_percent"],
                actual_value=summary.peak_cpu_percent,
                test_name="resource_benchmark",
                timestamp=report.generated_at,
                message=f"Peak CPU usage ({summary.peak_cpu_percent:.1f}%) exceeds threshold ({self.thresholds['cpu_percent']:.1f}%)"
            ))

        if summary.peak_memory_percent > self.thresholds["memory_percent"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="warning",
                metric="peak_memory_percent",
                threshold=self.thresholds["memory_percent"],
                actual_value=summary.peak_memory_percent,
                test_name="resource_benchmark",
                timestamp=report.generated_at,
                message=f"Peak memory usage ({summary.peak_memory_percent:.1f}%) exceeds threshold ({self.thresholds['memory_percent']:.1f}%)"
            ))

        # Check error rate thresholds
        if summary.error_rate > self.thresholds["error_rate"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="critical",
                metric="error_rate",
                threshold=self.thresholds["error_rate"],
                actual_value=summary.error_rate,
                test_name="load_test",
                timestamp=report.generated_at,
                message=f"Error rate ({summary.error_rate:.2%}) exceeds critical threshold ({self.thresholds['error_rate']:.2%})"
            ))

        if summary.overall_success_rate < self.thresholds["success_rate"]:
            alerts.append(PerformanceAlert(
                alert_id=str(uuid4()),
                severity="warning",
                metric="overall_success_rate",
                threshold=self.thresholds["success_rate"],
                actual_value=summary.overall_success_rate,
                test_name="load_test",
                timestamp=report.generated_at,
                message=f"Success rate ({summary.overall_success_rate:.2%}) below threshold ({self.thresholds['success_rate']:.2%})"
            ))

        report.alerts = alerts

        # Log alerts
        for alert in alerts:
            if alert.severity == "critical":
                self.logger.error("CRITICAL ALERT: %s", alert.message)
            else:
                self.logger.warning("ALERT: %s", alert.message)

    def _generate_recommendations(self, report: PerformanceReport) -> None:
        """Generate performance recommendations based on analysis."""

        recommendations = []
        summary = report.summary_metrics

        # Latency recommendations
        if summary.p95_latency_ms > self.thresholds["latency_p95_ms"]:
            recommendations.append(
                "Consider optimizing slow endpoints or adding caching to improve P95 latency"
            )

        if summary.p99_latency_ms > self.thresholds["latency_p99_ms"]:
            recommendations.append(
                "Investigate outlier requests causing high P99 latency - check for resource contention or slow dependencies"
            )

        # Throughput recommendations
        if summary.sustained_rps < self.thresholds["throughput_rps"]:
            recommendations.append(
                "System throughput is below target - consider horizontal scaling or performance optimization"
            )

        # Resource recommendations
        if summary.peak_cpu_percent > self.thresholds["cpu_percent"]:
            recommendations.append(
                "High CPU usage detected - consider CPU optimization or adding more compute resources"
            )

        if summary.peak_memory_percent > self.thresholds["memory_percent"]:
            recommendations.append(
                "High memory usage detected - check for memory leaks or consider increasing memory allocation"
            )

        # Error rate recommendations
        if summary.error_rate > self.thresholds["error_rate"]:
            recommendations.append(
                "High error rate detected - investigate failed requests and improve error handling"
            )

        # Trend-based recommendations
        for trend in report.trends:
            if trend.trend_direction == "degrading" and trend.confidence_level > 0.7:
                recommendations.append(
                    f"Degrading trend detected in {trend.metric_name} ({trend.trend_percentage:+.1f}%) - monitor closely and consider optimization"
                )

        # Add generic recommendations if no specific issues
        if not recommendations:
            recommendations.extend([
                "Performance metrics are within acceptable thresholds",
                "Continue monitoring for trends and maintain current optimization practices",
                "Consider establishing more aggressive performance targets for continued improvement"
            ])

        report.recommendations = recommendations

    def _generate_charts(self, report: PerformanceReport) -> None:
        """Generate performance visualization charts."""

        try:
            import matplotlib
            matplotlib.use('Agg')  # Use non-interactive backend

            charts_dir = self.reports_dir / f"charts_{report.report_id}"
            charts_dir.mkdir(exist_ok=True)

            # Set style
            plt.style.use('seaborn-v0_8')
            sns.set_palette("husl")

            # Generate latency chart
            if report.latency_results:
                self._generate_latency_chart(report.latency_results, charts_dir)
                report.charts_generated.append("latency_chart.png")

            # Generate throughput chart
            if report.throughput_results:
                self._generate_throughput_chart(report.throughput_results, charts_dir)
                report.charts_generated.append("throughput_chart.png")

            # Generate resource usage chart
            if report.resource_results:
                self._generate_resource_chart(report.resource_results, charts_dir)
                report.charts_generated.append("resource_chart.png")

            # Generate trend chart
            if report.trends:
                self._generate_trend_chart(report.trends, charts_dir)
                report.charts_generated.append("trend_chart.png")

            self.logger.info("Generated %d performance charts", len(report.charts_generated))

        except Exception as e:
            self.logger.error("Failed to generate charts: %s", e)

    def _generate_latency_chart(self, results: List[LatencyBenchmarkResult], charts_dir: Path) -> None:
        """Generate latency performance chart."""

        operations = [r.operation for r in results]
        mean_latencies = [r.mean_latency_ms for r in results]
        p95_latencies = [r.p95_latency_ms for r in results]
        p99_latencies = [r.p99_latency_ms for r in results]

        fig, ax = plt.subplots(figsize=(12, 6))

        x = range(len(operations))
        width = 0.25

        ax.bar([i - width for i in x], mean_latencies, width, label='Mean', alpha=0.8)
        ax.bar(x, p95_latencies, width, label='P95', alpha=0.8)
        ax.bar([i + width for i in x], p99_latencies, width, label='P99', alpha=0.8)

        ax.set_xlabel('Operations')
        ax.set_ylabel('Latency (ms)')
        ax.set_title('Latency Benchmark Results')
        ax.set_xticks(x)
        ax.set_xticklabels(operations, rotation=45, ha='right')
        ax.legend()
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(charts_dir / "latency_chart.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _generate_throughput_chart(self, results: List[ThroughputResult], charts_dir: Path) -> None:
        """Generate throughput performance chart."""

        operations = [r.operation for r in results]
        avg_rps = [r.average_rps for r in results]
        peak_rps = [r.peak_rps for r in results]

        fig, ax = plt.subplots(figsize=(12, 6))

        x = range(len(operations))
        width = 0.35

        ax.bar([i - width/2 for i in x], avg_rps, width, label='Average RPS', alpha=0.8)
        ax.bar([i + width/2 for i in x], peak_rps, width, label='Peak RPS', alpha=0.8)

        ax.set_xlabel('Operations')
        ax.set_ylabel('Requests per Second')
        ax.set_title('Throughput Benchmark Results')
        ax.set_xticks(x)
        ax.set_xticklabels(operations, rotation=45, ha='right')
        ax.legend()
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(charts_dir / "throughput_chart.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _generate_resource_chart(self, results: List[ResourceBenchmarkResult], charts_dir: Path) -> None:
        """Generate resource usage chart."""

        operations = [r.operation for r in results]
        cpu_usage = [r.peak_cpu_percent for r in results]
        memory_usage = [r.peak_memory_percent for r in results]

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))

        # CPU usage chart
        ax1.bar(operations, cpu_usage, alpha=0.8, color='skyblue')
        ax1.set_ylabel('CPU Usage (%)')
        ax1.set_title('Peak CPU Usage by Operation')
        ax1.set_xticklabels(operations, rotation=45, ha='right')
        ax1.grid(True, alpha=0.3)

        # Memory usage chart
        ax2.bar(operations, memory_usage, alpha=0.8, color='lightcoral')
        ax2.set_ylabel('Memory Usage (%)')
        ax2.set_title('Peak Memory Usage by Operation')
        ax2.set_xticklabels(operations, rotation=45, ha='right')
        ax2.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(charts_dir / "resource_chart.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _generate_trend_chart(self, trends: List[PerformanceTrend], charts_dir: Path) -> None:
        """Generate performance trend chart."""

        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        axes = axes.flatten()

        for i, trend in enumerate(trends[:4]):  # Show up to 4 trends
            if i >= len(axes):
                break

            ax = axes[i]

            if trend.data_points:
                timestamps, values = zip(*trend.data_points)
                ax.plot(timestamps, values, marker='o', linewidth=2, markersize=4)
                ax.set_title(f'{trend.metric_name.replace("_", " ").title()}\n'
                           f'Trend: {trend.trend_direction} ({trend.trend_percentage:+.1f}%)')
                ax.set_ylabel('Value')
                ax.grid(True, alpha=0.3)

                # Format x-axis dates
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
                ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
                plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)

        # Hide unused subplots
        for i in range(len(trends), len(axes)):
            axes[i].set_visible(False)

        plt.tight_layout()
        plt.savefig(charts_dir / "trend_chart.png", dpi=150, bbox_inches='tight')
        plt.close()

    def _save_report(self, report: PerformanceReport) -> None:
        """Save performance report to file."""

        # Save JSON report
        json_file = self.reports_dir / f"performance_report_{report.report_id}.json"

        try:
            # Convert report to JSON-serializable format
            report_dict = asdict(report)

            # Convert datetime objects to ISO strings
            def convert_datetime(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                elif isinstance(obj, dict):
                    return {k: convert_datetime(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert_datetime(v) for v in obj]
                else:
                    return obj

            report_dict = convert_datetime(report_dict)

            with open(json_file, 'w') as f:
                json.dump(report_dict, f, indent=2)

            self.logger.info("Saved performance report to %s", json_file)

        except Exception as e:
            self.logger.error("Failed to save performance report: %s", e)

    def _update_historical_data(self, metrics: PerformanceMetrics) -> None:
        """Update historical performance data."""

        self.historical_data.append(metrics)

        # Keep only recent data (last 90 days)
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=90)
        self.historical_data = [
            data for data in self.historical_data
            if data.timestamp >= cutoff_date
        ]

        self._save_historical_data()

    def generate_summary_dashboard(self) -> str:
        """Generate a summary dashboard HTML."""

        if not self.historical_data:
            return "<html><body><h1>No performance data available</h1></body></html>"

        latest_metrics = self.historical_data[-1]

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Nova Forge Performance Dashboard</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .metric {{ display: inline-block; margin: 10px; padding: 15px; border: 1px solid #ddd; border-radius: 5px; }}
                .good {{ background-color: #d4edda; }}
                .warning {{ background-color: #fff3cd; }}
                .critical {{ background-color: #f8d7da; }}
                h1, h2 {{ color: #333; }}
                .timestamp {{ color: #666; font-size: 0.9em; }}
            </style>
        </head>
        <body>
            <h1>Nova Forge Performance Dashboard</h1>
            <p class="timestamp">Last updated: {latest_metrics.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}</p>

            <h2>Current Performance Metrics</h2>

            <div class="metric {'good' if latest_metrics.mean_latency_ms < 100 else 'warning' if latest_metrics.mean_latency_ms < 500 else 'critical'}">
                <strong>Mean Latency</strong><br>
                {latest_metrics.mean_latency_ms:.1f} ms
            </div>

            <div class="metric {'good' if latest_metrics.p95_latency_ms < 200 else 'warning' if latest_metrics.p95_latency_ms < 1000 else 'critical'}">
                <strong>P95 Latency</strong><br>
                {latest_metrics.p95_latency_ms:.1f} ms
            </div>

            <div class="metric {'good' if latest_metrics.peak_rps > 100 else 'warning' if latest_metrics.peak_rps > 50 else 'critical'}">
                <strong>Peak Throughput</strong><br>
                {latest_metrics.peak_rps:.1f} RPS
            </div>

            <div class="metric {'good' if latest_metrics.peak_cpu_percent < 50 else 'warning' if latest_metrics.peak_cpu_percent < 80 else 'critical'}">
                <strong>Peak CPU</strong><br>
                {latest_metrics.peak_cpu_percent:.1f}%
            </div>

            <div class="metric {'good' if latest_metrics.peak_memory_percent < 60 else 'warning' if latest_metrics.peak_memory_percent < 80 else 'critical'}">
                <strong>Peak Memory</strong><br>
                {latest_metrics.peak_memory_percent:.1f}%
            </div>

            <div class="metric {'good' if latest_metrics.overall_success_rate > 0.99 else 'warning' if latest_metrics.overall_success_rate > 0.95 else 'critical'}">
                <strong>Success Rate</strong><br>
                {latest_metrics.overall_success_rate:.2%}
            </div>

            <h2>Test Summary</h2>
            <p>Total Tests: {latest_metrics.test_count}</p>
            <p>Failed Tests: {latest_metrics.failed_tests}</p>
            <p>Test Duration: {latest_metrics.test_duration_seconds:.1f} seconds</p>

        </body>
        </html>
        """

        dashboard_file = self.reports_dir / "dashboard.html"
        with open(dashboard_file, 'w') as f:
            f.write(html)

        return html


if __name__ == "__main__":
    """Run performance reporting directly."""

    # Example usage
    reporter = PerformanceReporter()

    # Generate sample report
    print("Generating sample performance report...")

    # Create mock data for demonstration
    from datetime import datetime, timezone

    sample_metrics = PerformanceMetrics(
        test_suite="sample",
        timestamp=datetime.now(timezone.utc),
        mean_latency_ms=150.0,
        p95_latency_ms=300.0,
        p99_latency_ms=500.0,
        peak_rps=75.0,
        sustained_rps=60.0,
        peak_cpu_percent=65.0,
        peak_memory_percent=55.0,
        overall_success_rate=0.98,
        error_rate=0.02,
        test_count=10,
        failed_tests=1,
        test_duration_seconds=600.0
    )

    # Add to historical data and generate dashboard
    reporter.historical_data.append(sample_metrics)
    dashboard_html = reporter.generate_summary_dashboard()

    print("Sample dashboard generated:")
    print(f"Dashboard saved to: {reporter.reports_dir / 'dashboard.html'}")