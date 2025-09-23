"""
Trend Analyzer for Nova Forge Performance Regression Detection

This module analyzes performance trends over time to identify patterns,
seasonal variations, and gradual performance degradations that might
not be caught by simple baseline comparisons.
"""

import logging
import sqlite3
import json
import math
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from statistics import mean, stdev


class TrendDirection(Enum):
    """Direction of performance trends."""
    IMPROVING = "improving"
    STABLE = "stable"
    DECLINING = "declining"
    VOLATILE = "volatile"


class TrendStrength(Enum):
    """Strength of the detected trend."""
    STRONG = "strong"        # Clear trend with high confidence
    MODERATE = "moderate"    # Noticeable trend with medium confidence
    WEAK = "weak"           # Slight trend with low confidence
    NONE = "none"           # No clear trend


@dataclass
class TrendPoint:
    """Single data point in a trend analysis."""
    timestamp: str
    value: float
    smoothed_value: Optional[float] = None


@dataclass
class TrendAnalysis:
    """Complete trend analysis for a metric."""
    metric_name: str
    direction: TrendDirection
    strength: TrendStrength
    slope: float
    correlation_coefficient: float
    confidence_score: float
    data_points: List[TrendPoint]
    trend_start_date: str
    analysis_period_days: int
    seasonal_patterns: Dict[str, Any]
    anomalies: List[Dict[str, Any]]
    summary: str
    recommendations: List[str]


@dataclass
class SeasonalPattern:
    """Represents a seasonal pattern in performance data."""
    pattern_type: str  # "daily", "weekly", "monthly"
    period_length: int
    amplitude: float
    phase_offset: float
    confidence: float


class TrendAnalyzer:
    """
    Analyzes performance trends to identify patterns and gradual changes.

    Uses various statistical methods including linear regression, moving averages,
    seasonal decomposition, and anomaly detection to provide comprehensive
    trend analysis for performance metrics.
    """

    def __init__(self, db_path: str, config: Optional[Dict[str, Any]] = None):
        """Initialize the trend analyzer."""
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path
        self.config = config or self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration for trend analysis."""
        return {
            # Analysis parameters
            "default_analysis_days": 30,
            "minimum_data_points": 10,
            "smoothing_window": 5,

            # Trend detection thresholds
            "trend_correlation_threshold": 0.7,
            "strong_trend_threshold": 0.8,
            "moderate_trend_threshold": 0.6,
            "slope_significance_threshold": 0.05,

            # Anomaly detection
            "anomaly_threshold": 2.5,  # Standard deviations
            "enable_anomaly_detection": True,

            # Seasonal analysis
            "enable_seasonal_analysis": True,
            "seasonal_periods": [1, 7, 30],  # Daily, weekly, monthly

            # Confidence scoring
            "min_confidence_score": 0.6,
            "data_quality_weight": 0.3,
            "trend_consistency_weight": 0.4,
            "statistical_significance_weight": 0.3
        }

    async def analyze_metric_trend(
        self,
        metric_name: str,
        days: int = 30,
        include_seasonal: bool = True,
        include_anomalies: bool = True
    ) -> Optional[TrendAnalysis]:
        """
        Analyze trend for a specific metric.

        Args:
            metric_name: Name of the metric to analyze
            days: Number of days to analyze
            include_seasonal: Whether to include seasonal analysis
            include_anomalies: Whether to detect anomalies

        Returns:
            TrendAnalysis or None if insufficient data
        """
        self.logger.info(f"Analyzing trend for {metric_name} over {days} days")

        try:
            # Get time series data
            data_points = await self._get_time_series_data(metric_name, days)

            if len(data_points) < self.config["minimum_data_points"]:
                self.logger.warning(
                    f"Insufficient data for trend analysis: {len(data_points)} points"
                )
                return None

            # Apply smoothing
            smoothed_data = self._apply_smoothing(data_points)

            # Calculate trend metrics
            direction, strength, slope, correlation = self._calculate_trend_metrics(smoothed_data)

            # Calculate confidence score
            confidence_score = self._calculate_confidence_score(data_points, correlation, slope)

            # Seasonal analysis
            seasonal_patterns = {}
            if include_seasonal and self.config["enable_seasonal_analysis"]:
                seasonal_patterns = await self._analyze_seasonal_patterns(data_points)

            # Anomaly detection
            anomalies = []
            if include_anomalies and self.config["enable_anomaly_detection"]:
                anomalies = self._detect_anomalies(data_points, smoothed_data)

            # Generate summary and recommendations
            summary = self._generate_trend_summary(direction, strength, slope, seasonal_patterns)
            recommendations = self._generate_trend_recommendations(
                direction, strength, metric_name, seasonal_patterns, anomalies
            )

            # Create trend analysis
            analysis = TrendAnalysis(
                metric_name=metric_name,
                direction=direction,
                strength=strength,
                slope=slope,
                correlation_coefficient=correlation,
                confidence_score=confidence_score,
                data_points=smoothed_data,
                trend_start_date=(datetime.utcnow() - timedelta(days=days)).isoformat(),
                analysis_period_days=days,
                seasonal_patterns=seasonal_patterns,
                anomalies=anomalies,
                summary=summary,
                recommendations=recommendations
            )

            self.logger.info(
                f"Trend analysis completed for {metric_name}: "
                f"{direction.value} trend with {strength.value} strength"
            )

            return analysis

        except Exception as e:
            self.logger.error(f"Error analyzing trend for {metric_name}: {e}")
            return None

    async def analyze_multiple_metrics(
        self,
        metric_names: List[str],
        days: int = 30
    ) -> Dict[str, Optional[TrendAnalysis]]:
        """Analyze trends for multiple metrics."""
        self.logger.info(f"Analyzing trends for {len(metric_names)} metrics")

        results = {}
        for metric_name in metric_names:
            results[metric_name] = await self.analyze_metric_trend(metric_name, days)

        return results

    async def _get_time_series_data(self, metric_name: str, days: int) -> List[TrendPoint]:
        """Get time series data for a metric."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

            cursor.execute("""
                SELECT timestamp, value FROM performance_metrics
                WHERE metric_name = ? AND timestamp > ?
                ORDER BY timestamp ASC
            """, (metric_name, cutoff_date))

            rows = cursor.fetchall()
            conn.close()

            return [TrendPoint(timestamp=row[0], value=row[1]) for row in rows]

        except Exception as e:
            self.logger.error(f"Error getting time series data: {e}")
            return []

    def _apply_smoothing(self, data_points: List[TrendPoint]) -> List[TrendPoint]:
        """Apply smoothing to reduce noise in the data."""
        if len(data_points) < self.config["smoothing_window"]:
            return data_points

        window = self.config["smoothing_window"]
        smoothed_points = []

        for i, point in enumerate(data_points):
            # Calculate moving average
            start_idx = max(0, i - window // 2)
            end_idx = min(len(data_points), i + window // 2 + 1)

            window_values = [data_points[j].value for j in range(start_idx, end_idx)]
            smoothed_value = mean(window_values)

            smoothed_point = TrendPoint(
                timestamp=point.timestamp,
                value=point.value,
                smoothed_value=smoothed_value
            )
            smoothed_points.append(smoothed_point)

        return smoothed_points

    def _calculate_trend_metrics(
        self,
        data_points: List[TrendPoint]
    ) -> Tuple[TrendDirection, TrendStrength, float, float]:
        """Calculate trend direction, strength, slope, and correlation."""
        if len(data_points) < 2:
            return TrendDirection.STABLE, TrendStrength.NONE, 0.0, 0.0

        # Use smoothed values if available, otherwise raw values
        y_values = [p.smoothed_value if p.smoothed_value is not None else p.value for p in data_points]
        x_values = list(range(len(y_values)))

        # Calculate linear regression
        slope, correlation = self._linear_regression(x_values, y_values)

        # Determine direction
        direction = self._determine_direction(slope, correlation)

        # Determine strength
        strength = self._determine_strength(correlation)

        return direction, strength, slope, correlation

    def _linear_regression(self, x_values: List[float], y_values: List[float]) -> Tuple[float, float]:
        """Calculate linear regression slope and correlation coefficient."""
        n = len(x_values)
        if n < 2:
            return 0.0, 0.0

        # Calculate means
        x_mean = mean(x_values)
        y_mean = mean(y_values)

        # Calculate slope and correlation
        numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
        x_variance = sum((x - x_mean) ** 2 for x in x_values)
        y_variance = sum((y - y_mean) ** 2 for y in y_values)

        if x_variance == 0:
            return 0.0, 0.0

        slope = numerator / x_variance

        if y_variance == 0:
            correlation = 0.0
        else:
            correlation = numerator / (math.sqrt(x_variance * y_variance))

        return slope, correlation

    def _determine_direction(self, slope: float, correlation: float) -> TrendDirection:
        """Determine trend direction based on slope and correlation."""
        abs_correlation = abs(correlation)

        if abs_correlation < self.config["trend_correlation_threshold"]:
            return TrendDirection.VOLATILE if abs_correlation > 0.3 else TrendDirection.STABLE

        if slope > self.config["slope_significance_threshold"]:
            return TrendDirection.IMPROVING
        elif slope < -self.config["slope_significance_threshold"]:
            return TrendDirection.DECLINING
        else:
            return TrendDirection.STABLE

    def _determine_strength(self, correlation: float) -> TrendStrength:
        """Determine trend strength based on correlation coefficient."""
        abs_correlation = abs(correlation)

        if abs_correlation >= self.config["strong_trend_threshold"]:
            return TrendStrength.STRONG
        elif abs_correlation >= self.config["moderate_trend_threshold"]:
            return TrendStrength.MODERATE
        elif abs_correlation >= self.config["trend_correlation_threshold"]:
            return TrendStrength.WEAK
        else:
            return TrendStrength.NONE

    def _calculate_confidence_score(
        self,
        data_points: List[TrendPoint],
        correlation: float,
        slope: float
    ) -> float:
        """Calculate confidence score for the trend analysis."""
        # Data quality score (based on sample size and consistency)
        data_quality = min(1.0, len(data_points) / (self.config["minimum_data_points"] * 2))

        # Trend consistency (based on correlation)
        trend_consistency = abs(correlation)

        # Statistical significance (based on slope and sample size)
        statistical_significance = min(1.0, abs(slope) * math.sqrt(len(data_points)) / 10)

        # Weighted combination
        confidence = (
            data_quality * self.config["data_quality_weight"] +
            trend_consistency * self.config["trend_consistency_weight"] +
            statistical_significance * self.config["statistical_significance_weight"]
        )

        return min(1.0, confidence)

    async def _analyze_seasonal_patterns(
        self,
        data_points: List[TrendPoint]
    ) -> Dict[str, Any]:
        """Analyze seasonal patterns in the data."""
        patterns = {}

        try:
            values = [p.value for p in data_points]

            for period in self.config["seasonal_periods"]:
                if len(values) >= period * 2:  # Need at least 2 full cycles
                    pattern = self._detect_seasonal_pattern(values, period)
                    if pattern and pattern.confidence > 0.5:
                        pattern_name = {1: "daily", 7: "weekly", 30: "monthly"}.get(period, f"period_{period}")
                        patterns[pattern_name] = {
                            "period": pattern.period_length,
                            "amplitude": pattern.amplitude,
                            "confidence": pattern.confidence
                        }

        except Exception as e:
            self.logger.error(f"Error analyzing seasonal patterns: {e}")

        return patterns

    def _detect_seasonal_pattern(self, values: List[float], period: int) -> Optional[SeasonalPattern]:
        """Detect seasonal pattern with specific period."""
        if len(values) < period * 2:
            return None

        try:
            # Calculate autocorrelation at the specified lag
            autocorr = self._calculate_autocorrelation(values, period)

            if autocorr > 0.5:  # Threshold for seasonal pattern detection
                # Calculate amplitude (variation within the pattern)
                amplitude = self._calculate_seasonal_amplitude(values, period)

                return SeasonalPattern(
                    pattern_type="seasonal",
                    period_length=period,
                    amplitude=amplitude,
                    phase_offset=0,  # Simplified for now
                    confidence=autocorr
                )

        except Exception as e:
            self.logger.error(f"Error detecting seasonal pattern: {e}")

        return None

    def _calculate_autocorrelation(self, values: List[float], lag: int) -> float:
        """Calculate autocorrelation at specified lag."""
        if len(values) <= lag:
            return 0.0

        # Create lagged series
        original = values[lag:]
        lagged = values[:-lag]

        if not original or not lagged:
            return 0.0

        # Calculate correlation
        _, correlation = self._linear_regression(original, lagged)
        return abs(correlation)

    def _calculate_seasonal_amplitude(self, values: List[float], period: int) -> float:
        """Calculate amplitude of seasonal variation."""
        if len(values) < period:
            return 0.0

        # Group values by position in period
        period_groups = [[] for _ in range(period)]
        for i, value in enumerate(values):
            period_groups[i % period].append(value)

        # Calculate mean for each position
        period_means = [mean(group) if group else 0 for group in period_groups]

        # Calculate amplitude as range of period means
        if period_means:
            return max(period_means) - min(period_means)

        return 0.0

    def _detect_anomalies(
        self,
        data_points: List[TrendPoint],
        smoothed_data: List[TrendPoint]
    ) -> List[Dict[str, Any]]:
        """Detect anomalies in the performance data."""
        anomalies = []

        try:
            # Use smoothed data for anomaly detection
            smoothed_values = [p.smoothed_value for p in smoothed_data if p.smoothed_value is not None]

            if len(smoothed_values) < 3:
                return anomalies

            # Calculate statistics
            values_mean = mean(smoothed_values)
            values_std = stdev(smoothed_values)

            if values_std == 0:
                return anomalies

            threshold = self.config["anomaly_threshold"]

            # Check each point
            for i, point in enumerate(data_points):
                z_score = abs(point.value - values_mean) / values_std

                if z_score > threshold:
                    anomalies.append({
                        "timestamp": point.timestamp,
                        "value": point.value,
                        "expected_value": values_mean,
                        "z_score": z_score,
                        "severity": "high" if z_score > threshold * 1.5 else "medium"
                    })

        except Exception as e:
            self.logger.error(f"Error detecting anomalies: {e}")

        return anomalies

    def _generate_trend_summary(
        self,
        direction: TrendDirection,
        strength: TrendStrength,
        slope: float,
        seasonal_patterns: Dict[str, Any]
    ) -> str:
        """Generate human-readable trend summary."""
        direction_desc = {
            TrendDirection.IMPROVING: "improving",
            TrendDirection.DECLINING: "declining",
            TrendDirection.STABLE: "stable",
            TrendDirection.VOLATILE: "volatile"
        }

        strength_desc = {
            TrendStrength.STRONG: "strong",
            TrendStrength.MODERATE: "moderate",
            TrendStrength.WEAK: "weak",
            TrendStrength.NONE: "no clear"
        }

        summary = f"Performance shows a {strength_desc[strength]} {direction_desc[direction]} trend"

        if slope != 0:
            slope_desc = "increasing" if slope > 0 else "decreasing"
            summary += f" with {slope_desc} slope of {abs(slope):.4f}"

        if seasonal_patterns:
            pattern_names = list(seasonal_patterns.keys())
            summary += f". Seasonal patterns detected: {', '.join(pattern_names)}"

        return summary

    def _generate_trend_recommendations(
        self,
        direction: TrendDirection,
        strength: TrendStrength,
        metric_name: str,
        seasonal_patterns: Dict[str, Any],
        anomalies: List[Dict[str, Any]]
    ) -> List[str]:
        """Generate actionable recommendations based on trend analysis."""
        recommendations = []

        # Direction-based recommendations
        if direction == TrendDirection.DECLINING and strength in [TrendStrength.MODERATE, TrendStrength.STRONG]:
            recommendations.extend([
                f"Performance degradation trend detected for {metric_name}",
                "Investigate recent changes that might be causing gradual performance decline",
                "Consider proactive optimization before the trend becomes critical"
            ])

        elif direction == TrendDirection.VOLATILE:
            recommendations.extend([
                f"High volatility detected in {metric_name}",
                "Investigate sources of performance instability",
                "Consider implementing performance smoothing or load balancing"
            ])

        # Seasonal pattern recommendations
        if seasonal_patterns:
            recommendations.append("Seasonal patterns detected - consider predictive scaling")
            for pattern_name, pattern_data in seasonal_patterns.items():
                recommendations.append(
                    f"Prepare for {pattern_name} performance variations "
                    f"(amplitude: {pattern_data['amplitude']:.2f})"
                )

        # Anomaly recommendations
        if anomalies:
            high_severity_anomalies = [a for a in anomalies if a.get("severity") == "high"]
            if high_severity_anomalies:
                recommendations.append(
                    f"High-severity anomalies detected ({len(high_severity_anomalies)} instances)"
                )
                recommendations.append("Investigate root causes of performance spikes")

        # General recommendations
        if strength == TrendStrength.NONE:
            recommendations.append("No clear trend detected - continue monitoring")
        elif direction == TrendDirection.IMPROVING:
            recommendations.append("Positive trend detected - document successful changes")

        return recommendations