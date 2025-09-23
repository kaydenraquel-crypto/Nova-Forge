"""Advanced test reporting service with analytics and trending."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, UTC, timedelta
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import statistics
from collections import defaultdict

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ..models import (
    TestSuiteModel,
    TestExecutionModel,
    TestResultModel,
    TestEnvironmentModel,
    TestStatus,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.testing.reporting")


class ReportType(str, Enum):
    """Test report types."""
    EXECUTION_SUMMARY = "execution_summary"
    COVERAGE_ANALYSIS = "coverage_analysis"
    PERFORMANCE_TRENDS = "performance_trends"
    FAILURE_ANALYSIS = "failure_analysis"
    ENVIRONMENT_UTILIZATION = "environment_utilization"
    QUALITY_METRICS = "quality_metrics"


class TrendDirection(str, Enum):
    """Trend direction indicators."""
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    VOLATILE = "volatile"


@dataclass
class TestMetric:
    """Individual test metric."""
    name: str
    value: float
    unit: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TrendAnalysis:
    """Trend analysis result."""
    metric_name: str
    direction: TrendDirection
    change_rate: float
    confidence: float
    data_points: List[Tuple[datetime, float]]
    summary: str


@dataclass
class TestReport:
    """Comprehensive test report."""
    report_id: str
    report_type: ReportType
    generated_at: datetime
    time_period: Tuple[datetime, datetime]
    summary: Dict[str, Any]
    metrics: List[TestMetric]
    trends: List[TrendAnalysis]
    insights: List[str]
    recommendations: List[str]
    raw_data: Dict[str, Any] = field(default_factory=dict)


class TestAnalyticsEngine:
    """Advanced test analytics and trending engine."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.metrics_cache: Dict[str, List[TestMetric]] = defaultdict(list)
        self.trend_cache: Dict[str, TrendAnalysis] = {}
        self.cache_ttl = timedelta(minutes=5)
        self.last_cache_update = datetime.now(UTC)

    async def calculate_test_metrics(
        self,
        start_date: datetime,
        end_date: datetime,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[TestMetric]:
        """Calculate comprehensive test metrics for a time period."""
        with self.session_manager.get_session() as session:
            # Base query for test executions in period
            base_query = session.query(TestExecutionModel).filter(
                TestExecutionModel.created_at >= start_date,
                TestExecutionModel.created_at <= end_date
            )

            # Apply filters
            if filters:
                if "test_suite_ids" in filters:
                    base_query = base_query.filter(
                        TestExecutionModel.test_suite_id.in_(filters["test_suite_ids"])
                    )
                if "environment_ids" in filters:
                    base_query = base_query.filter(
                        TestExecutionModel.environment_id.in_(filters["environment_ids"])
                    )
                if "triggered_by" in filters:
                    base_query = base_query.filter(
                        TestExecutionModel.triggered_by == filters["triggered_by"]
                    )

            executions = base_query.all()

            if not executions:
                return []

            metrics = []

            # Basic execution metrics
            total_executions = len(executions)
            passed_executions = len([e for e in executions if e.status == TestStatus.PASSED])
            failed_executions = len([e for e in executions if e.status == TestStatus.FAILED])
            cancelled_executions = len([e for e in executions if e.status == TestStatus.CANCELLED])

            success_rate = passed_executions / total_executions if total_executions > 0 else 0

            metrics.extend([
                TestMetric("total_executions", total_executions, "count", datetime.now(UTC)),
                TestMetric("success_rate", success_rate * 100, "percentage", datetime.now(UTC)),
                TestMetric("failure_rate", (failed_executions / total_executions * 100) if total_executions > 0 else 0, "percentage", datetime.now(UTC)),
                TestMetric("cancellation_rate", (cancelled_executions / total_executions * 100) if total_executions > 0 else 0, "percentage", datetime.now(UTC)),
            ])

            # Duration metrics
            completed_executions = [e for e in executions if e.duration_seconds is not None]
            if completed_executions:
                durations = [e.duration_seconds for e in completed_executions]
                avg_duration = statistics.mean(durations)
                median_duration = statistics.median(durations)
                p95_duration = statistics.quantiles(durations, n=20)[18] if len(durations) >= 20 else max(durations)

                metrics.extend([
                    TestMetric("avg_execution_duration", avg_duration, "seconds", datetime.now(UTC)),
                    TestMetric("median_execution_duration", median_duration, "seconds", datetime.now(UTC)),
                    TestMetric("p95_execution_duration", p95_duration, "seconds", datetime.now(UTC)),
                ])

            # Test case level metrics
            test_results_query = session.query(TestResultModel).join(TestExecutionModel).filter(
                TestExecutionModel.created_at >= start_date,
                TestExecutionModel.created_at <= end_date
            )

            if filters:
                if "test_suite_ids" in filters:
                    test_results_query = test_results_query.filter(
                        TestExecutionModel.test_suite_id.in_(filters["test_suite_ids"])
                    )

            test_results = test_results_query.all()

            if test_results:
                total_test_cases = len(test_results)
                passed_test_cases = len([r for r in test_results if r.status == TestStatus.PASSED])
                failed_test_cases = len([r for r in test_results if r.status == TestStatus.FAILED])
                skipped_test_cases = len([r for r in test_results if r.status == TestStatus.SKIPPED])

                test_case_success_rate = passed_test_cases / total_test_cases if total_test_cases > 0 else 0

                metrics.extend([
                    TestMetric("total_test_cases", total_test_cases, "count", datetime.now(UTC)),
                    TestMetric("test_case_success_rate", test_case_success_rate * 100, "percentage", datetime.now(UTC)),
                    TestMetric("test_case_failure_rate", (failed_test_cases / total_test_cases * 100) if total_test_cases > 0 else 0, "percentage", datetime.now(UTC)),
                ])

                # Test case duration metrics
                test_durations = [r.duration_seconds for r in test_results if r.duration_seconds is not None]
                if test_durations:
                    avg_test_duration = statistics.mean(test_durations)
                    metrics.append(TestMetric("avg_test_case_duration", avg_test_duration, "seconds", datetime.now(UTC)))

            # Environment utilization metrics
            env_usage = defaultdict(int)
            for execution in executions:
                if execution.environment_id:
                    env_usage[execution.environment_id] += 1

            if env_usage:
                most_used_env = max(env_usage, key=env_usage.get)
                metrics.append(TestMetric("most_used_environment", most_used_env, "environment_id", datetime.now(UTC)))

            return metrics

    async def analyze_trends(
        self,
        metric_name: str,
        days: int = 30,
        granularity: str = "daily"
    ) -> TrendAnalysis:
        """Analyze trends for a specific metric."""
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        # Check cache
        cache_key = f"{metric_name}_{days}_{granularity}"
        if cache_key in self.trend_cache:
            cached_trend = self.trend_cache[cache_key]
            if (datetime.now(UTC) - cached_trend.data_points[-1][0]) < self.cache_ttl:
                return cached_trend

        with self.session_manager.get_session() as session:
            # Get time-series data for the metric
            data_points = await self._get_metric_time_series(
                session, metric_name, start_date, end_date, granularity
            )

            if len(data_points) < 2:
                return TrendAnalysis(
                    metric_name=metric_name,
                    direction=TrendDirection.STABLE,
                    change_rate=0.0,
                    confidence=0.0,
                    data_points=data_points,
                    summary="Insufficient data for trend analysis"
                )

            # Calculate trend direction and rate
            values = [point[1] for point in data_points]

            # Simple linear regression to determine trend
            n = len(values)
            x_values = list(range(n))

            # Calculate slope
            x_mean = sum(x_values) / n
            y_mean = sum(values) / n

            numerator = sum((x_values[i] - x_mean) * (values[i] - y_mean) for i in range(n))
            denominator = sum((x_values[i] - x_mean) ** 2 for i in range(n))

            slope = numerator / denominator if denominator != 0 else 0

            # Calculate R-squared for confidence
            y_pred = [slope * x + (y_mean - slope * x_mean) for x in x_values]
            ss_res = sum((values[i] - y_pred[i]) ** 2 for i in range(n))
            ss_tot = sum((values[i] - y_mean) ** 2 for i in range(n))
            r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

            # Determine trend direction
            change_rate = (slope / y_mean * 100) if y_mean != 0 else 0

            if abs(change_rate) < 1:  # Less than 1% change
                direction = TrendDirection.STABLE
            elif abs(slope) / statistics.stdev(values) < 0.5:  # Low signal-to-noise ratio
                direction = TrendDirection.VOLATILE
            elif slope > 0:
                direction = TrendDirection.INCREASING
            else:
                direction = TrendDirection.DECREASING

            # Generate summary
            summary = self._generate_trend_summary(metric_name, direction, change_rate, r_squared)

            trend = TrendAnalysis(
                metric_name=metric_name,
                direction=direction,
                change_rate=change_rate,
                confidence=r_squared,
                data_points=data_points,
                summary=summary
            )

            # Cache the result
            self.trend_cache[cache_key] = trend

            return trend

    async def _get_metric_time_series(
        self,
        session: Session,
        metric_name: str,
        start_date: datetime,
        end_date: datetime,
        granularity: str
    ) -> List[Tuple[datetime, float]]:
        """Get time series data for a metric."""
        data_points = []

        if granularity == "daily":
            current_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
            while current_date <= end_date:
                next_date = current_date + timedelta(days=1)

                # Calculate metric for this day
                metrics = await self.calculate_test_metrics(current_date, next_date)
                metric_value = next((m.value for m in metrics if m.name == metric_name), 0.0)

                data_points.append((current_date, metric_value))
                current_date = next_date

        elif granularity == "hourly":
            current_date = start_date.replace(minute=0, second=0, microsecond=0)
            while current_date <= end_date:
                next_date = current_date + timedelta(hours=1)

                # Calculate metric for this hour
                metrics = await self.calculate_test_metrics(current_date, next_date)
                metric_value = next((m.value for m in metrics if m.name == metric_name), 0.0)

                data_points.append((current_date, metric_value))
                current_date = next_date

        return data_points

    def _generate_trend_summary(
        self,
        metric_name: str,
        direction: TrendDirection,
        change_rate: float,
        confidence: float
    ) -> str:
        """Generate human-readable trend summary."""
        confidence_text = "high" if confidence > 0.8 else "medium" if confidence > 0.5 else "low"

        if direction == TrendDirection.STABLE:
            return f"{metric_name} has been stable with {confidence_text} confidence"
        elif direction == TrendDirection.INCREASING:
            return f"{metric_name} is increasing by {abs(change_rate):.1f}% with {confidence_text} confidence"
        elif direction == TrendDirection.DECREASING:
            return f"{metric_name} is decreasing by {abs(change_rate):.1f}% with {confidence_text} confidence"
        else:
            return f"{metric_name} shows volatile behavior with {confidence_text} confidence"

    async def generate_insights(self, metrics: List[TestMetric], trends: List[TrendAnalysis]) -> List[str]:
        """Generate actionable insights from metrics and trends."""
        insights = []

        # Success rate insights
        success_rate_metric = next((m for m in metrics if m.name == "success_rate"), None)
        if success_rate_metric:
            if success_rate_metric.value < 80:
                insights.append(f"Success rate is {success_rate_metric.value:.1f}%, below recommended 80% threshold")
            elif success_rate_metric.value > 95:
                insights.append(f"Excellent success rate of {success_rate_metric.value:.1f}%")

        # Performance insights
        duration_metric = next((m for m in metrics if m.name == "avg_execution_duration"), None)
        if duration_metric and duration_metric.value > 300:  # 5 minutes
            insights.append(f"Average execution time of {duration_metric.value:.1f}s may indicate performance issues")

        # Trend insights
        success_rate_trend = next((t for t in trends if t.metric_name == "success_rate"), None)
        if success_rate_trend:
            if success_rate_trend.direction == TrendDirection.DECREASING and success_rate_trend.confidence > 0.7:
                insights.append("Success rate is declining - investigate recent changes")
            elif success_rate_trend.direction == TrendDirection.INCREASING and success_rate_trend.confidence > 0.7:
                insights.append("Success rate is improving - recent improvements are paying off")

        duration_trend = next((t for t in trends if t.metric_name == "avg_execution_duration"), None)
        if duration_trend:
            if duration_trend.direction == TrendDirection.INCREASING and duration_trend.confidence > 0.7:
                insights.append("Execution times are increasing - consider performance optimization")

        # Failure pattern insights
        failure_rate_metric = next((m for m in metrics if m.name == "failure_rate"), None)
        if failure_rate_metric and failure_rate_metric.value > 10:
            insights.append(f"High failure rate of {failure_rate_metric.value:.1f}% - review failing test cases")

        return insights

    async def generate_recommendations(self, metrics: List[TestMetric], trends: List[TrendAnalysis], insights: List[str]) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []

        # Performance recommendations
        duration_metric = next((m for m in metrics if m.name == "avg_execution_duration"), None)
        if duration_metric and duration_metric.value > 300:
            recommendations.append("Consider implementing parallel test execution to reduce total runtime")
            recommendations.append("Profile slow test cases and optimize or split them")

        # Success rate recommendations
        success_rate_metric = next((m for m in metrics if m.name == "success_rate"), None)
        if success_rate_metric and success_rate_metric.value < 85:
            recommendations.append("Investigate and fix consistently failing test cases")
            recommendations.append("Review test environment stability and configuration")

        # Trend-based recommendations
        for trend in trends:
            if trend.direction == TrendDirection.DECREASING and trend.confidence > 0.7:
                if "success_rate" in trend.metric_name:
                    recommendations.append("Declining success rate - implement stricter code review and testing requirements")
                elif "duration" in trend.metric_name:
                    recommendations.append("Performance is degrading - consider implementing performance regression testing")

        # General recommendations
        if len([m for m in metrics if m.name == "total_executions"]) > 0:
            recommendations.append("Consider implementing automated test result analysis and alerting")
            recommendations.append("Set up automated performance benchmarks and thresholds")

        return recommendations


class TestReportingService:
    """Advanced test reporting service."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.analytics_engine = TestAnalyticsEngine(session_manager)

    async def generate_execution_summary_report(
        self,
        start_date: datetime,
        end_date: datetime,
        filters: Optional[Dict[str, Any]] = None
    ) -> TestReport:
        """Generate comprehensive execution summary report."""
        # Calculate metrics
        metrics = await self.analytics_engine.calculate_test_metrics(start_date, end_date, filters)

        # Analyze trends for key metrics
        trends = []
        key_metrics = ["success_rate", "avg_execution_duration", "total_executions"]
        for metric_name in key_metrics:
            try:
                trend = await self.analytics_engine.analyze_trends(metric_name, days=30)
                trends.append(trend)
            except Exception as e:
                logger.warning(f"Failed to analyze trend for {metric_name}: {e}")

        # Generate insights and recommendations
        insights = await self.analytics_engine.generate_insights(metrics, trends)
        recommendations = await self.analytics_engine.generate_recommendations(metrics, trends, insights)

        # Create summary
        summary = {
            "report_type": ReportType.EXECUTION_SUMMARY,
            "time_period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "duration_days": (end_date - start_date).days
            },
            "key_metrics": {
                metric.name: {"value": metric.value, "unit": metric.unit}
                for metric in metrics[:10]  # Top 10 metrics
            }
        }

        return TestReport(
            report_id=f"exec_summary_{int(datetime.now(UTC).timestamp())}",
            report_type=ReportType.EXECUTION_SUMMARY,
            generated_at=datetime.now(UTC),
            time_period=(start_date, end_date),
            summary=summary,
            metrics=metrics,
            trends=trends,
            insights=insights,
            recommendations=recommendations
        )

    async def generate_failure_analysis_report(
        self,
        start_date: datetime,
        end_date: datetime,
        filters: Optional[Dict[str, Any]] = None
    ) -> TestReport:
        """Generate detailed failure analysis report."""
        with self.session_manager.get_session() as session:
            # Get failed test results
            failed_results_query = session.query(TestResultModel).join(TestExecutionModel).filter(
                TestExecutionModel.created_at >= start_date,
                TestExecutionModel.created_at <= end_date,
                TestResultModel.status == TestStatus.FAILED
            )

            if filters and "test_suite_ids" in filters:
                failed_results_query = failed_results_query.filter(
                    TestExecutionModel.test_suite_id.in_(filters["test_suite_ids"])
                )

            failed_results = failed_results_query.all()

            # Analyze failure patterns
            failure_patterns = defaultdict(int)
            error_patterns = defaultdict(int)

            for result in failed_results:
                failure_patterns[result.test_case_name] += 1
                if result.error_message:
                    # Simple error categorization
                    error_type = result.error_message.split(":")[0] if ":" in result.error_message else "Unknown"
                    error_patterns[error_type] += 1

            # Create metrics
            metrics = [
                TestMetric("total_failures", len(failed_results), "count", datetime.now(UTC)),
                TestMetric("unique_failing_tests", len(failure_patterns), "count", datetime.now(UTC)),
                TestMetric("unique_error_types", len(error_patterns), "count", datetime.now(UTC)),
            ]

            # Top failing tests
            top_failing = sorted(failure_patterns.items(), key=lambda x: x[1], reverse=True)[:10]

            # Top error types
            top_errors = sorted(error_patterns.items(), key=lambda x: x[1], reverse=True)[:10]

            summary = {
                "report_type": ReportType.FAILURE_ANALYSIS,
                "total_failures": len(failed_results),
                "top_failing_tests": [{"test": test, "failures": count} for test, count in top_failing],
                "top_error_types": [{"error": error, "count": count} for error, count in top_errors],
            }

            insights = [
                f"Most failing test: {top_failing[0][0]} with {top_failing[0][1]} failures" if top_failing else "No significant failure patterns",
                f"Most common error: {top_errors[0][0]} with {top_errors[0][1]} occurrences" if top_errors else "No error patterns identified",
            ]

            recommendations = [
                "Focus on stabilizing the most frequently failing tests",
                "Investigate and address the most common error types",
                "Consider implementing retry logic for transient failures",
            ] if failed_results else ["Excellent! No failures to analyze in this period."]

            return TestReport(
                report_id=f"failure_analysis_{int(datetime.now(UTC).timestamp())}",
                report_type=ReportType.FAILURE_ANALYSIS,
                generated_at=datetime.now(UTC),
                time_period=(start_date, end_date),
                summary=summary,
                metrics=metrics,
                trends=[],  # Trends calculated separately if needed
                insights=insights,
                recommendations=recommendations,
                raw_data={
                    "failure_patterns": dict(failure_patterns),
                    "error_patterns": dict(error_patterns),
                }
            )

    async def generate_performance_trends_report(
        self,
        days: int = 30,
        granularity: str = "daily"
    ) -> TestReport:
        """Generate performance trends report."""
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        # Analyze trends for performance metrics
        performance_metrics = [
            "avg_execution_duration",
            "median_execution_duration",
            "p95_execution_duration",
            "avg_test_case_duration"
        ]

        trends = []
        for metric_name in performance_metrics:
            try:
                trend = await self.analytics_engine.analyze_trends(metric_name, days, granularity)
                trends.append(trend)
            except Exception as e:
                logger.warning(f"Failed to analyze trend for {metric_name}: {e}")

        # Calculate current performance metrics
        current_metrics = await self.analytics_engine.calculate_test_metrics(
            start_date, end_date
        )

        # Performance insights
        insights = []
        for trend in trends:
            if trend.direction == TrendDirection.INCREASING and trend.confidence > 0.7:
                insights.append(f"{trend.metric_name} is trending upward by {trend.change_rate:.1f}%")
            elif trend.direction == TrendDirection.DECREASING and trend.confidence > 0.7:
                insights.append(f"{trend.metric_name} is improving, decreasing by {abs(trend.change_rate):.1f}%")

        recommendations = await self.analytics_engine.generate_recommendations(
            current_metrics, trends, insights
        )

        summary = {
            "report_type": ReportType.PERFORMANCE_TRENDS,
            "analysis_period": f"{days} days",
            "granularity": granularity,
            "trends_analyzed": len(trends),
            "performance_direction": "improving" if any(
                t.direction == TrendDirection.DECREASING and "duration" in t.metric_name
                for t in trends
            ) else "stable"
        }

        return TestReport(
            report_id=f"perf_trends_{int(datetime.now(UTC).timestamp())}",
            report_type=ReportType.PERFORMANCE_TRENDS,
            generated_at=datetime.now(UTC),
            time_period=(start_date, end_date),
            summary=summary,
            metrics=current_metrics,
            trends=trends,
            insights=insights,
            recommendations=recommendations
        )

    async def get_dashboard_metrics(self, days: int = 7) -> Dict[str, Any]:
        """Get key metrics for testing dashboard."""
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days)

        metrics = await self.analytics_engine.calculate_test_metrics(start_date, end_date)

        # Convert to dashboard format
        dashboard_data = {
            "summary": {},
            "trends": {},
            "top_metrics": {},
            "time_period": f"last_{days}_days"
        }

        # Extract key metrics
        for metric in metrics:
            if metric.name in ["total_executions", "success_rate", "avg_execution_duration", "total_test_cases"]:
                dashboard_data["summary"][metric.name] = {
                    "value": metric.value,
                    "unit": metric.unit,
                    "timestamp": metric.timestamp.isoformat()
                }

        # Get trend directions for key metrics
        try:
            success_trend = await self.analytics_engine.analyze_trends("success_rate", days=days)
            duration_trend = await self.analytics_engine.analyze_trends("avg_execution_duration", days=days)

            dashboard_data["trends"] = {
                "success_rate": success_trend.direction.value,
                "execution_duration": duration_trend.direction.value
            }
        except Exception as e:
            logger.warning(f"Failed to calculate trends for dashboard: {e}")

        return dashboard_data