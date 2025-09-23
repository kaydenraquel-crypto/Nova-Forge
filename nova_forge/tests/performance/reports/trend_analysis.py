"""Trend Analysis Suite for Nova Forge Performance Data.

This module provides advanced trend analysis, anomaly detection, and
predictive analytics for performance monitoring and optimization.
"""

from __future__ import annotations

import json
import logging
import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import uuid4

import numpy as np
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import DBSCAN
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error

from .performance_report import PerformanceMetrics, PerformanceTrend


@dataclass
class AnomalyDetection:
    """Anomaly detection result."""

    metric_name: str
    timestamp: datetime
    value: float
    expected_value: float
    deviation_score: float
    anomaly_type: str  # "spike", "dip", "drift", "outlier"
    severity: str  # "low", "medium", "high", "critical"
    confidence: float  # 0-1 confidence score
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PerformanceForecast:
    """Performance forecast result."""

    metric_name: str
    forecast_horizon_days: int
    forecast_points: List[Tuple[datetime, float, float, float]]  # (timestamp, value, lower_bound, upper_bound)
    model_accuracy: float
    trend_direction: str
    confidence_interval: float
    seasonal_patterns: Dict[str, float] = field(default_factory=dict)
    risk_assessment: str = "low"  # "low", "medium", "high"


@dataclass
class PerformancePattern:
    """Detected performance pattern."""

    pattern_id: str
    pattern_type: str  # "seasonal", "cyclical", "trending", "volatile"
    description: str
    metrics_involved: List[str]
    pattern_strength: float  # 0-1 strength of pattern
    time_period: str  # "hourly", "daily", "weekly", "monthly"
    discovered_at: datetime
    confidence: float


@dataclass
class CorrelationAnalysis:
    """Correlation analysis between metrics."""

    metric_pair: Tuple[str, str]
    correlation_coefficient: float
    correlation_type: str  # "positive", "negative", "none"
    statistical_significance: float  # p-value
    relationship_strength: str  # "weak", "moderate", "strong"
    causal_direction: Optional[str] = None  # "A->B", "B->A", "bidirectional", "unknown"


@dataclass
class TrendAnalysisResult:
    """Comprehensive trend analysis result."""

    analysis_id: str
    generated_at: datetime
    time_period: Tuple[datetime, datetime]
    metrics_analyzed: List[str]

    # Trend analysis
    trends: List[PerformanceTrend] = field(default_factory=list)

    # Anomaly detection
    anomalies: List[AnomalyDetection] = field(default_factory=list)

    # Forecasting
    forecasts: List[PerformanceForecast] = field(default_factory=list)

    # Pattern detection
    patterns: List[PerformancePattern] = field(default_factory=list)

    # Correlation analysis
    correlations: List[CorrelationAnalysis] = field(default_factory=list)

    # Risk assessment
    risk_factors: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)


class TrendAnalyzer:
    """Advanced trend analysis and forecasting for performance data."""

    def __init__(
        self,
        data_dir: Path = Path("performance_data"),
        logger: Optional[logging.Logger] = None
    ):
        """Initialize trend analyzer."""
        self.data_dir = Path(data_dir)
        self.logger = logger or logging.getLogger("nova_forge.trend_analysis")

        # Analysis configuration
        self.anomaly_threshold = 2.5  # Standard deviations for anomaly detection
        self.correlation_threshold = 0.5  # Minimum correlation coefficient
        self.trend_significance = 0.05  # P-value threshold for trend significance
        self.forecast_confidence = 0.95  # Confidence interval for forecasts

        # Load historical data
        self.historical_data: List[PerformanceMetrics] = []
        self._load_historical_data()

    def _load_historical_data(self) -> None:
        """Load historical performance data for analysis."""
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

                # Sort by timestamp
                self.historical_data.sort(key=lambda x: x.timestamp)

                self.logger.info("Loaded %d historical data points for trend analysis",
                               len(self.historical_data))

            except Exception as e:
                self.logger.warning("Failed to load historical data: %s", e)

    def analyze_trends(
        self,
        metrics_to_analyze: Optional[List[str]] = None,
        time_period: Optional[Tuple[datetime, datetime]] = None
    ) -> TrendAnalysisResult:
        """Perform comprehensive trend analysis."""

        analysis_id = str(uuid4())
        generated_at = datetime.now(timezone.utc)

        if time_period is None:
            # Default to last 30 days
            end_time = generated_at
            start_time = end_time - timedelta(days=30)
            time_period = (start_time, end_time)

        if metrics_to_analyze is None:
            metrics_to_analyze = [
                "mean_latency_ms", "p95_latency_ms", "p99_latency_ms",
                "peak_rps", "sustained_rps", "peak_cpu_percent",
                "peak_memory_percent", "overall_success_rate", "error_rate"
            ]

        self.logger.info("Starting comprehensive trend analysis for %d metrics",
                        len(metrics_to_analyze))

        # Filter data for time period
        filtered_data = [
            data for data in self.historical_data
            if time_period[0] <= data.timestamp <= time_period[1]
        ]

        if len(filtered_data) < 3:
            self.logger.warning("Insufficient data for trend analysis: %d points",
                              len(filtered_data))
            return TrendAnalysisResult(
                analysis_id=analysis_id,
                generated_at=generated_at,
                time_period=time_period,
                metrics_analyzed=metrics_to_analyze
            )

        result = TrendAnalysisResult(
            analysis_id=analysis_id,
            generated_at=generated_at,
            time_period=time_period,
            metrics_analyzed=metrics_to_analyze
        )

        # Perform different types of analysis
        self._detect_trends(filtered_data, metrics_to_analyze, result)
        self._detect_anomalies(filtered_data, metrics_to_analyze, result)
        self._generate_forecasts(filtered_data, metrics_to_analyze, result)
        self._detect_patterns(filtered_data, metrics_to_analyze, result)
        self._analyze_correlations(filtered_data, metrics_to_analyze, result)
        self._assess_risks(result)
        self._generate_recommendations(result)

        self.logger.info("Trend analysis completed: %d trends, %d anomalies, %d forecasts",
                        len(result.trends), len(result.anomalies), len(result.forecasts))

        return result

    def _detect_trends(
        self,
        data: List[PerformanceMetrics],
        metrics: List[str],
        result: TrendAnalysisResult
    ) -> None:
        """Detect performance trends using statistical analysis."""

        for metric_name in metrics:
            try:
                values = []
                timestamps = []

                for data_point in data:
                    value = getattr(data_point, metric_name, 0)
                    if value > 0 or metric_name in ["error_rate"]:  # Allow zero for error rates
                        values.append(value)
                        timestamps.append(data_point.timestamp)

                if len(values) < 3:
                    continue

                # Convert timestamps to numeric values for regression
                epoch_times = [(ts - timestamps[0]).total_seconds() for ts in timestamps]

                # Linear regression for trend detection
                slope, intercept, r_value, p_value, std_err = stats.linregress(epoch_times, values)

                # Calculate trend metrics
                duration_seconds = (timestamps[-1] - timestamps[0]).total_seconds()
                if duration_seconds > 0:
                    trend_per_day = slope * 86400  # Convert to per-day trend

                    if values[0] != 0:
                        percentage_change = (trend_per_day / values[0]) * 100
                    else:
                        percentage_change = 0

                    # Determine trend direction and significance
                    if p_value < self.trend_significance:
                        if abs(percentage_change) < 1:  # Less than 1% change per day
                            trend_direction = "stable"
                        elif slope > 0:
                            if metric_name in ["peak_rps", "sustained_rps", "overall_success_rate"]:
                                trend_direction = "improving"
                            else:
                                trend_direction = "degrading"
                        else:
                            if metric_name in ["peak_rps", "sustained_rps", "overall_success_rate"]:
                                trend_direction = "degrading"
                            else:
                                trend_direction = "improving"
                    else:
                        trend_direction = "stable"

                    # Data points for visualization
                    data_points = list(zip(timestamps, values))

                    trend = PerformanceTrend(
                        metric_name=metric_name,
                        time_period="custom",
                        trend_direction=trend_direction,
                        trend_percentage=percentage_change,
                        confidence_level=1 - p_value if p_value < 1 else 0,
                        data_points=data_points
                    )

                    result.trends.append(trend)

            except Exception as e:
                self.logger.error("Failed to detect trend for %s: %s", metric_name, e)

    def _detect_anomalies(
        self,
        data: List[PerformanceMetrics],
        metrics: List[str],
        result: TrendAnalysisResult
    ) -> None:
        """Detect anomalies using statistical methods and machine learning."""

        for metric_name in metrics:
            try:
                values = []
                timestamps = []

                for data_point in data:
                    value = getattr(data_point, metric_name, 0)
                    if value > 0 or metric_name in ["error_rate"]:
                        values.append(value)
                        timestamps.append(data_point.timestamp)

                if len(values) < 5:  # Need minimum data for anomaly detection
                    continue

                # Statistical anomaly detection (Z-score)
                mean_val = statistics.mean(values)
                std_val = statistics.stdev(values) if len(values) > 1 else 0

                if std_val > 0:
                    for i, (timestamp, value) in enumerate(zip(timestamps, values)):
                        z_score = abs((value - mean_val) / std_val)

                        if z_score > self.anomaly_threshold:
                            # Determine anomaly type
                            if value > mean_val:
                                anomaly_type = "spike"
                            else:
                                anomaly_type = "dip"

                            # Determine severity
                            if z_score > 4:
                                severity = "critical"
                            elif z_score > 3:
                                severity = "high"
                            elif z_score > 2.5:
                                severity = "medium"
                            else:
                                severity = "low"

                            anomaly = AnomalyDetection(
                                metric_name=metric_name,
                                timestamp=timestamp,
                                value=value,
                                expected_value=mean_val,
                                deviation_score=z_score,
                                anomaly_type=anomaly_type,
                                severity=severity,
                                confidence=min(1.0, z_score / 5.0),
                                context={
                                    "mean": mean_val,
                                    "std": std_val,
                                    "data_points": len(values)
                                }
                            )

                            result.anomalies.append(anomaly)

                # DBSCAN clustering for outlier detection
                if len(values) >= 10:
                    self._detect_clustering_anomalies(
                        metric_name, timestamps, values, result
                    )

            except Exception as e:
                self.logger.error("Failed to detect anomalies for %s: %s", metric_name, e)

    def _detect_clustering_anomalies(
        self,
        metric_name: str,
        timestamps: List[datetime],
        values: List[float],
        result: TrendAnalysisResult
    ) -> None:
        """Detect anomalies using DBSCAN clustering."""

        try:
            # Prepare data for clustering
            scaler = StandardScaler()
            scaled_values = scaler.fit_transform(np.array(values).reshape(-1, 1))

            # DBSCAN clustering
            dbscan = DBSCAN(eps=0.5, min_samples=3)
            clusters = dbscan.fit_predict(scaled_values)

            # Points labeled as -1 are outliers
            for i, (timestamp, value, cluster) in enumerate(zip(timestamps, values, clusters)):
                if cluster == -1:  # Outlier
                    anomaly = AnomalyDetection(
                        metric_name=metric_name,
                        timestamp=timestamp,
                        value=value,
                        expected_value=statistics.mean(values),
                        deviation_score=3.0,  # Placeholder score
                        anomaly_type="outlier",
                        severity="medium",
                        confidence=0.8,
                        context={
                            "detection_method": "clustering",
                            "cluster_id": int(cluster)
                        }
                    )

                    result.anomalies.append(anomaly)

        except Exception as e:
            self.logger.error("Clustering anomaly detection failed for %s: %s", metric_name, e)

    def _generate_forecasts(
        self,
        data: List[PerformanceMetrics],
        metrics: List[str],
        result: TrendAnalysisResult
    ) -> None:
        """Generate performance forecasts using time series analysis."""

        forecast_days = 7  # Forecast 7 days ahead

        for metric_name in metrics:
            try:
                values = []
                timestamps = []

                for data_point in data:
                    value = getattr(data_point, metric_name, 0)
                    if value > 0 or metric_name in ["error_rate"]:
                        values.append(value)
                        timestamps.append(data_point.timestamp)

                if len(values) < 7:  # Need minimum data for forecasting
                    continue

                # Simple linear regression forecast
                epoch_times = [(ts - timestamps[0]).total_seconds() for ts in timestamps]

                # Fit linear model
                X = np.array(epoch_times).reshape(-1, 1)
                y = np.array(values)

                model = LinearRegression()
                model.fit(X, y)

                # Calculate model accuracy
                y_pred = model.predict(X)
                mse = mean_squared_error(y, y_pred)
                accuracy = max(0, 1 - (mse / np.var(y))) if np.var(y) > 0 else 0

                # Generate forecast points
                forecast_points = []
                last_timestamp = timestamps[-1]

                for day in range(1, forecast_days + 1):
                    forecast_time = last_timestamp + timedelta(days=day)
                    forecast_epoch = (forecast_time - timestamps[0]).total_seconds()

                    predicted_value = model.predict([[forecast_epoch]])[0]

                    # Calculate confidence interval (simplified)
                    std_error = math.sqrt(mse)
                    confidence_margin = 1.96 * std_error  # 95% confidence

                    lower_bound = predicted_value - confidence_margin
                    upper_bound = predicted_value + confidence_margin

                    forecast_points.append((
                        forecast_time,
                        float(predicted_value),
                        float(lower_bound),
                        float(upper_bound)
                    ))

                # Determine trend direction
                slope = model.coef_[0]
                if abs(slope) < 0.01:
                    trend_direction = "stable"
                elif slope > 0:
                    if metric_name in ["peak_rps", "sustained_rps", "overall_success_rate"]:
                        trend_direction = "improving"
                    else:
                        trend_direction = "degrading"
                else:
                    if metric_name in ["peak_rps", "sustained_rps", "overall_success_rate"]:
                        trend_direction = "degrading"
                    else:
                        trend_direction = "improving"

                # Risk assessment based on trend and variance
                variance_coefficient = std_error / abs(statistics.mean(values)) if statistics.mean(values) != 0 else 0

                if variance_coefficient > 0.5 or trend_direction == "degrading":
                    risk_assessment = "high"
                elif variance_coefficient > 0.3:
                    risk_assessment = "medium"
                else:
                    risk_assessment = "low"

                forecast = PerformanceForecast(
                    metric_name=metric_name,
                    forecast_horizon_days=forecast_days,
                    forecast_points=forecast_points,
                    model_accuracy=float(accuracy),
                    trend_direction=trend_direction,
                    confidence_interval=self.forecast_confidence,
                    risk_assessment=risk_assessment
                )

                result.forecasts.append(forecast)

            except Exception as e:
                self.logger.error("Failed to generate forecast for %s: %s", metric_name, e)

    def _detect_patterns(
        self,
        data: List[PerformanceMetrics],
        metrics: List[str],
        result: TrendAnalysisResult
    ) -> None:
        """Detect recurring patterns in performance data."""

        # Simple pattern detection - check for cyclical patterns
        for metric_name in metrics:
            try:
                values = []
                timestamps = []

                for data_point in data:
                    value = getattr(data_point, metric_name, 0)
                    if value > 0 or metric_name in ["error_rate"]:
                        values.append(value)
                        timestamps.append(data_point.timestamp)

                if len(values) < 14:  # Need at least 2 weeks of data
                    continue

                # Check for daily patterns (simplified)
                daily_patterns = self._analyze_daily_patterns(timestamps, values)

                if daily_patterns["strength"] > 0.3:
                    pattern = PerformancePattern(
                        pattern_id=str(uuid4()),
                        pattern_type="daily",
                        description=f"Daily pattern detected in {metric_name}",
                        metrics_involved=[metric_name],
                        pattern_strength=daily_patterns["strength"],
                        time_period="daily",
                        discovered_at=datetime.now(timezone.utc),
                        confidence=daily_patterns["strength"]
                    )

                    result.patterns.append(pattern)

            except Exception as e:
                self.logger.error("Failed to detect patterns for %s: %s", metric_name, e)

    def _analyze_daily_patterns(
        self,
        timestamps: List[datetime],
        values: List[float]
    ) -> Dict[str, float]:
        """Analyze daily patterns in time series data."""

        try:
            # Group by hour of day
            hourly_data = {}
            for timestamp, value in zip(timestamps, values):
                hour = timestamp.hour
                if hour not in hourly_data:
                    hourly_data[hour] = []
                hourly_data[hour].append(value)

            # Calculate hourly averages
            hourly_averages = {
                hour: statistics.mean(values)
                for hour, values in hourly_data.items()
                if len(values) >= 2
            }

            if len(hourly_averages) < 8:  # Need data for at least 8 hours
                return {"strength": 0.0}

            # Calculate pattern strength based on variance between hours
            avg_values = list(hourly_averages.values())
            overall_mean = statistics.mean(avg_values)
            variance = statistics.variance(avg_values) if len(avg_values) > 1 else 0

            # Normalize pattern strength (0-1)
            if overall_mean > 0:
                pattern_strength = min(1.0, variance / (overall_mean ** 2))
            else:
                pattern_strength = 0.0

            return {"strength": pattern_strength}

        except Exception:
            return {"strength": 0.0}

    def _analyze_correlations(
        self,
        data: List[PerformanceMetrics],
        metrics: List[str],
        result: TrendAnalysisResult
    ) -> None:
        """Analyze correlations between different performance metrics."""

        # Build correlation matrix
        metric_data = {}

        for metric_name in metrics:
            values = []
            for data_point in data:
                value = getattr(data_point, metric_name, 0)
                values.append(value)
            metric_data[metric_name] = values

        # Calculate pairwise correlations
        for i, metric1 in enumerate(metrics):
            for j, metric2 in enumerate(metrics):
                if i >= j:  # Avoid duplicates and self-correlation
                    continue

                try:
                    values1 = metric_data[metric1]
                    values2 = metric_data[metric2]

                    # Filter out zero values for better correlation
                    paired_values = [
                        (v1, v2) for v1, v2 in zip(values1, values2)
                        if v1 > 0 and v2 > 0
                    ]

                    if len(paired_values) < 5:
                        continue

                    v1_filtered, v2_filtered = zip(*paired_values)

                    # Calculate Pearson correlation
                    correlation, p_value = stats.pearsonr(v1_filtered, v2_filtered)

                    if abs(correlation) >= self.correlation_threshold and p_value < 0.05:
                        # Determine correlation type and strength
                        if correlation > 0:
                            correlation_type = "positive"
                        else:
                            correlation_type = "negative"

                        if abs(correlation) >= 0.8:
                            strength = "strong"
                        elif abs(correlation) >= 0.5:
                            strength = "moderate"
                        else:
                            strength = "weak"

                        correlation_analysis = CorrelationAnalysis(
                            metric_pair=(metric1, metric2),
                            correlation_coefficient=float(correlation),
                            correlation_type=correlation_type,
                            statistical_significance=float(p_value),
                            relationship_strength=strength
                        )

                        result.correlations.append(correlation_analysis)

                except Exception as e:
                    self.logger.error("Failed to analyze correlation between %s and %s: %s",
                                    metric1, metric2, e)

    def _assess_risks(self, result: TrendAnalysisResult) -> None:
        """Assess performance risks based on trends and anomalies."""

        risk_factors = []

        # Check for degrading trends
        degrading_trends = [
            trend for trend in result.trends
            if trend.trend_direction == "degrading" and trend.confidence_level > 0.7
        ]

        if degrading_trends:
            risk_factors.append(
                f"{len(degrading_trends)} metrics showing degrading trends"
            )

        # Check for high-severity anomalies
        critical_anomalies = [
            anomaly for anomaly in result.anomalies
            if anomaly.severity in ["high", "critical"]
        ]

        if critical_anomalies:
            risk_factors.append(
                f"{len(critical_anomalies)} high-severity anomalies detected"
            )

        # Check forecasts for high-risk metrics
        high_risk_forecasts = [
            forecast for forecast in result.forecasts
            if forecast.risk_assessment == "high"
        ]

        if high_risk_forecasts:
            risk_factors.append(
                f"{len(high_risk_forecasts)} metrics forecasted as high-risk"
            )

        # Check for strong negative correlations that might indicate problems
        negative_correlations = [
            corr for corr in result.correlations
            if corr.correlation_type == "negative" and corr.relationship_strength == "strong"
        ]

        if negative_correlations:
            risk_factors.append(
                f"{len(negative_correlations)} strong negative correlations detected"
            )

        result.risk_factors = risk_factors

    def _generate_recommendations(self, result: TrendAnalysisResult) -> None:
        """Generate actionable recommendations based on analysis."""

        recommendations = []

        # Recommendations based on trends
        cpu_trends = [t for t in result.trends if "cpu" in t.metric_name and t.trend_direction == "degrading"]
        memory_trends = [t for t in result.trends if "memory" in t.metric_name and t.trend_direction == "degrading"]
        latency_trends = [t for t in result.trends if "latency" in t.metric_name and t.trend_direction == "degrading"]

        if cpu_trends:
            recommendations.append(
                "CPU usage trends are degrading - consider CPU optimization or scaling"
            )

        if memory_trends:
            recommendations.append(
                "Memory usage trends are degrading - investigate memory leaks or increase memory allocation"
            )

        if latency_trends:
            recommendations.append(
                "Latency trends are degrading - profile slow operations and optimize critical paths"
            )

        # Recommendations based on anomalies
        frequent_anomalies = {}
        for anomaly in result.anomalies:
            if anomaly.metric_name not in frequent_anomalies:
                frequent_anomalies[anomaly.metric_name] = 0
            frequent_anomalies[anomaly.metric_name] += 1

        for metric, count in frequent_anomalies.items():
            if count >= 3:
                recommendations.append(
                    f"Frequent anomalies in {metric} - investigate root causes for instability"
                )

        # Recommendations based on correlations
        strong_correlations = [
            c for c in result.correlations
            if c.relationship_strength == "strong"
        ]

        if strong_correlations:
            recommendations.append(
                f"Strong correlations detected between metrics - consider optimizing related systems together"
            )

        # Recommendations based on forecasts
        degrading_forecasts = [
            f for f in result.forecasts
            if f.trend_direction == "degrading" and f.model_accuracy > 0.7
        ]

        if degrading_forecasts:
            recommendations.append(
                "Performance degradation predicted - consider proactive optimization measures"
            )

        # Add generic recommendations if no specific issues
        if not recommendations:
            recommendations.extend([
                "Performance metrics are stable - continue current monitoring practices",
                "Consider establishing more aggressive performance targets",
                "Implement automated alerting for early detection of performance issues"
            ])

        result.recommendations = recommendations

    def export_analysis_report(self, result: TrendAnalysisResult, output_file: Path) -> None:
        """Export trend analysis results to a comprehensive report."""

        try:
            # Convert result to JSON-serializable format
            def convert_datetime(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                elif isinstance(obj, dict):
                    return {k: convert_datetime(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert_datetime(v) for v in obj]
                elif hasattr(obj, '__dict__'):
                    return convert_datetime(obj.__dict__)
                else:
                    return obj

            report_data = convert_datetime(result)

            with open(output_file, 'w') as f:
                json.dump(report_data, f, indent=2)

            self.logger.info("Exported trend analysis report to %s", output_file)

        except Exception as e:
            self.logger.error("Failed to export analysis report: %s", e)


if __name__ == "__main__":
    """Run trend analysis directly."""

    analyzer = TrendAnalyzer()

    # Generate sample data for demonstration
    import random
    from datetime import datetime, timezone, timedelta

    # Create sample historical data
    sample_data = []
    base_time = datetime.now(timezone.utc) - timedelta(days=30)

    for i in range(30):
        timestamp = base_time + timedelta(days=i)

        # Generate realistic performance data with trends
        metrics = PerformanceMetrics(
            test_suite="sample",
            timestamp=timestamp,
            mean_latency_ms=100 + random.gauss(0, 20) + i * 0.5,  # Slight degrading trend
            p95_latency_ms=200 + random.gauss(0, 40) + i * 1.0,
            p99_latency_ms=400 + random.gauss(0, 80) + i * 2.0,
            peak_rps=80 - i * 0.3 + random.gauss(0, 10),  # Degrading trend
            sustained_rps=60 - i * 0.2 + random.gauss(0, 8),
            peak_cpu_percent=50 + random.gauss(0, 15) + i * 0.8,
            peak_memory_percent=45 + random.gauss(0, 12) + i * 0.6,
            overall_success_rate=0.98 + random.gauss(0, 0.02),
            error_rate=0.02 + random.gauss(0, 0.01),
            test_count=10,
            failed_tests=random.randint(0, 2),
            test_duration_seconds=600
        )
        sample_data.append(metrics)

    analyzer.historical_data = sample_data

    print("Running trend analysis...")
    result = analyzer.analyze_trends()

    print(f"\nTrend Analysis Results:")
    print(f"- {len(result.trends)} trends detected")
    print(f"- {len(result.anomalies)} anomalies found")
    print(f"- {len(result.forecasts)} forecasts generated")
    print(f"- {len(result.patterns)} patterns discovered")
    print(f"- {len(result.correlations)} correlations identified")
    print(f"- {len(result.risk_factors)} risk factors")

    if result.recommendations:
        print(f"\nRecommendations:")
        for i, rec in enumerate(result.recommendations, 1):
            print(f"{i}. {rec}")

    # Export report
    output_file = Path("trend_analysis_report.json")
    analyzer.export_analysis_report(result, output_file)
    print(f"\nReport exported to: {output_file}")