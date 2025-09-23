"""
Baseline Manager for Nova Forge Performance Regression Detection

This module manages performance baselines by calculating and maintaining
historical performance baselines for various metrics, enabling accurate
regression detection.
"""

import logging
import sqlite3
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from statistics import mean, median, stdev


class BaselineCalculationMethod(Enum):
    """Methods for calculating performance baselines."""
    MEAN = "mean"
    MEDIAN = "median"
    PERCENTILE_90 = "percentile_90"
    PERCENTILE_95 = "percentile_95"
    ROLLING_MEAN = "rolling_mean"
    WEIGHTED_MEAN = "weighted_mean"


@dataclass
class PerformanceBaseline:
    """Represents a performance baseline for a specific metric."""
    metric_name: str
    metric_type: str
    value: float
    unit: str
    calculation_method: BaselineCalculationMethod
    sample_size: int
    confidence_interval: Tuple[float, float]
    created_at: str
    valid_until: str
    metadata: Dict[str, Any]


@dataclass
class BaselineStats:
    """Statistical information about a baseline calculation."""
    mean_value: float
    median_value: float
    std_deviation: float
    min_value: float
    max_value: float
    sample_count: int
    outliers_removed: int
    data_quality_score: float


class BaselineManager:
    """
    Manages performance baselines for regression detection.

    Calculates and maintains historical baselines using various statistical
    methods and provides baseline data for regression analysis.
    """

    def __init__(self, db_path: str, config: Optional[Dict[str, Any]] = None):
        """Initialize the baseline manager."""
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path
        self.config = config or self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration for baseline management."""
        return {
            # Baseline calculation settings
            "default_calculation_method": BaselineCalculationMethod.MEDIAN,
            "minimum_samples": 10,
            "outlier_threshold": 2.0,  # Standard deviations
            "confidence_level": 0.95,

            # Baseline validity settings
            "baseline_validity_days": 30,
            "auto_update_baselines": True,
            "update_frequency_hours": 24,

            # Data quality thresholds
            "min_data_quality_score": 0.7,
            "max_outlier_percentage": 0.2,

            # Metric-specific settings
            "metric_configs": {
                "response_time": {
                    "calculation_method": BaselineCalculationMethod.PERCENTILE_95,
                    "outlier_threshold": 3.0
                },
                "throughput": {
                    "calculation_method": BaselineCalculationMethod.MEAN,
                    "outlier_threshold": 2.5
                },
                "memory_usage": {
                    "calculation_method": BaselineCalculationMethod.PERCENTILE_90,
                    "outlier_threshold": 2.0
                }
            }
        }

    async def calculate_baseline(
        self,
        metric_name: str,
        metric_type: str,
        lookback_days: int = 30,
        calculation_method: Optional[BaselineCalculationMethod] = None
    ) -> Optional[PerformanceBaseline]:
        """
        Calculate baseline for a specific metric.

        Args:
            metric_name: Name of the metric
            metric_type: Type of the metric
            lookback_days: Number of days to look back for data
            calculation_method: Method to use for calculation

        Returns:
            PerformanceBaseline or None if insufficient data
        """
        self.logger.info(f"Calculating baseline for {metric_name}")

        try:
            # Get historical data
            historical_data = await self._get_historical_data(
                metric_name,
                metric_type,
                lookback_days
            )

            if len(historical_data) < self.config["minimum_samples"]:
                self.logger.warning(
                    f"Insufficient data for {metric_name}: {len(historical_data)} samples "
                    f"(minimum: {self.config['minimum_samples']})"
                )
                return None

            # Determine calculation method
            if not calculation_method:
                calculation_method = self._get_metric_calculation_method(metric_name, metric_type)

            # Remove outliers
            cleaned_data, outliers_removed = self._remove_outliers(
                historical_data,
                metric_name
            )

            if len(cleaned_data) < self.config["minimum_samples"]:
                self.logger.warning(f"Too many outliers removed for {metric_name}")
                return None

            # Calculate baseline value
            baseline_value = self._calculate_baseline_value(cleaned_data, calculation_method)

            # Calculate confidence interval
            confidence_interval = self._calculate_confidence_interval(
                cleaned_data,
                self.config["confidence_level"]
            )

            # Calculate statistics
            stats = self._calculate_baseline_stats(historical_data, cleaned_data, outliers_removed)

            # Check data quality
            data_quality_score = self._calculate_data_quality_score(stats)
            if data_quality_score < self.config["min_data_quality_score"]:
                self.logger.warning(
                    f"Poor data quality for {metric_name}: {data_quality_score:.2f}"
                )

            # Create baseline
            baseline = PerformanceBaseline(
                metric_name=metric_name,
                metric_type=metric_type,
                value=baseline_value,
                unit=self._get_metric_unit(metric_name),
                calculation_method=calculation_method,
                sample_size=len(cleaned_data),
                confidence_interval=confidence_interval,
                created_at=datetime.utcnow().isoformat(),
                valid_until=(datetime.utcnow() + timedelta(
                    days=self.config["baseline_validity_days"]
                )).isoformat(),
                metadata={
                    "stats": stats.__dict__,
                    "data_quality_score": data_quality_score,
                    "lookback_days": lookback_days
                }
            )

            # Store baseline
            await self._store_baseline(baseline)

            self.logger.info(
                f"Baseline calculated for {metric_name}: {baseline_value:.2f} "
                f"(method: {calculation_method.value}, samples: {len(cleaned_data)})"
            )

            return baseline

        except Exception as e:
            self.logger.error(f"Error calculating baseline for {metric_name}: {e}")
            return None

    async def get_baseline(
        self,
        metric_name: str,
        metric_type: str,
        lookback_days: int = 30
    ) -> Optional[PerformanceBaseline]:
        """
        Get existing baseline for a metric or calculate new one if needed.

        Args:
            metric_name: Name of the metric
            metric_type: Type of the metric
            lookback_days: Lookback period for calculation if needed

        Returns:
            PerformanceBaseline or None if not available
        """
        try:
            # Try to get existing valid baseline
            baseline = await self._get_stored_baseline(metric_name, metric_type)

            if baseline and self._is_baseline_valid(baseline):
                return baseline

            # Calculate new baseline if none exists or expired
            return await self.calculate_baseline(metric_name, metric_type, lookback_days)

        except Exception as e:
            self.logger.error(f"Error getting baseline for {metric_name}: {e}")
            return None

    async def update_baselines(self, metric_names: Optional[List[str]] = None) -> Dict[str, bool]:
        """
        Update baselines for specified metrics or all metrics.

        Args:
            metric_names: List of metric names to update, or None for all

        Returns:
            Dict mapping metric names to update success status
        """
        self.logger.info("Starting baseline update process")

        try:
            # Get metrics to update
            if metric_names:
                metrics_to_update = metric_names
            else:
                metrics_to_update = await self._get_all_metric_names()

            results = {}

            for metric_name in metrics_to_update:
                try:
                    # Get metric type (assuming we can derive it or have it stored)
                    metric_type = await self._get_metric_type(metric_name)
                    if not metric_type:
                        continue

                    baseline = await self.calculate_baseline(metric_name, metric_type)
                    results[metric_name] = baseline is not None

                except Exception as e:
                    self.logger.error(f"Error updating baseline for {metric_name}: {e}")
                    results[metric_name] = False

            success_count = sum(1 for success in results.values() if success)
            self.logger.info(
                f"Baseline update completed: {success_count}/{len(results)} metrics updated"
            )

            return results

        except Exception as e:
            self.logger.error(f"Error during baseline update: {e}")
            return {}

    def _get_metric_calculation_method(
        self,
        metric_name: str,
        metric_type: str
    ) -> BaselineCalculationMethod:
        """Get the appropriate calculation method for a metric."""
        # Check metric-specific configuration
        metric_config = self.config["metric_configs"].get(metric_type)
        if metric_config and "calculation_method" in metric_config:
            return metric_config["calculation_method"]

        # Use default method
        return self.config["default_calculation_method"]

    async def _get_historical_data(
        self,
        metric_name: str,
        metric_type: str,
        lookback_days: int
    ) -> List[float]:
        """Get historical performance data for a metric."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=lookback_days)).isoformat()

            cursor.execute("""
                SELECT value FROM performance_metrics
                WHERE metric_name = ? AND metric_type = ? AND timestamp > ?
                ORDER BY timestamp ASC
            """, (metric_name, metric_type, cutoff_date))

            data = [row[0] for row in cursor.fetchall()]
            conn.close()

            return data

        except Exception as e:
            self.logger.error(f"Error getting historical data: {e}")
            return []

    def _remove_outliers(
        self,
        data: List[float],
        metric_name: str
    ) -> Tuple[List[float], int]:
        """Remove outliers from data using statistical methods."""
        if len(data) < 3:
            return data, 0

        try:
            # Get outlier threshold for this metric
            metric_config = self.config["metric_configs"].get(metric_name, {})
            threshold = metric_config.get("outlier_threshold", self.config["outlier_threshold"])

            # Calculate statistics
            data_mean = mean(data)
            data_std = stdev(data) if len(data) > 1 else 0

            if data_std == 0:
                return data, 0

            # Remove outliers
            cleaned_data = []
            outliers_removed = 0

            for value in data:
                z_score = abs(value - data_mean) / data_std
                if z_score <= threshold:
                    cleaned_data.append(value)
                else:
                    outliers_removed += 1

            # Check if too many outliers were removed
            outlier_percentage = outliers_removed / len(data)
            if outlier_percentage > self.config["max_outlier_percentage"]:
                self.logger.warning(
                    f"High outlier percentage for {metric_name}: {outlier_percentage:.1%}"
                )

            return cleaned_data, outliers_removed

        except Exception as e:
            self.logger.error(f"Error removing outliers: {e}")
            return data, 0

    def _calculate_baseline_value(
        self,
        data: List[float],
        method: BaselineCalculationMethod
    ) -> float:
        """Calculate baseline value using specified method."""
        if not data:
            return 0.0

        if method == BaselineCalculationMethod.MEAN:
            return mean(data)
        elif method == BaselineCalculationMethod.MEDIAN:
            return median(data)
        elif method == BaselineCalculationMethod.PERCENTILE_90:
            return self._percentile(data, 0.90)
        elif method == BaselineCalculationMethod.PERCENTILE_95:
            return self._percentile(data, 0.95)
        elif method == BaselineCalculationMethod.ROLLING_MEAN:
            # Use mean of last 20% of data points
            window_size = max(1, len(data) // 5)
            return mean(data[-window_size:])
        elif method == BaselineCalculationMethod.WEIGHTED_MEAN:
            # Weight recent data points more heavily
            weights = [i + 1 for i in range(len(data))]
            weighted_sum = sum(w * v for w, v in zip(weights, data))
            return weighted_sum / sum(weights)
        else:
            return mean(data)

    def _percentile(self, data: List[float], percentile: float) -> float:
        """Calculate percentile value."""
        sorted_data = sorted(data)
        index = percentile * (len(sorted_data) - 1)

        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower = sorted_data[int(index)]
            upper = sorted_data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))

    def _calculate_confidence_interval(
        self,
        data: List[float],
        confidence_level: float
    ) -> Tuple[float, float]:
        """Calculate confidence interval for the baseline."""
        if len(data) < 2:
            data_mean = mean(data) if data else 0
            return (data_mean, data_mean)

        try:
            import scipy.stats as stats

            data_mean = mean(data)
            data_std = stdev(data)
            n = len(data)

            # Calculate margin of error
            confidence_interval = stats.t.interval(
                confidence_level,
                n - 1,
                loc=data_mean,
                scale=data_std / (n ** 0.5)
            )

            return confidence_interval

        except ImportError:
            # Fallback without scipy
            data_mean = mean(data)
            data_std = stdev(data)
            margin = 1.96 * data_std / (len(data) ** 0.5)  # Approximate 95% CI
            return (data_mean - margin, data_mean + margin)

    def _calculate_baseline_stats(
        self,
        original_data: List[float],
        cleaned_data: List[float],
        outliers_removed: int
    ) -> BaselineStats:
        """Calculate statistical information about baseline calculation."""
        if not cleaned_data:
            return BaselineStats(0, 0, 0, 0, 0, 0, outliers_removed, 0)

        return BaselineStats(
            mean_value=mean(cleaned_data),
            median_value=median(cleaned_data),
            std_deviation=stdev(cleaned_data) if len(cleaned_data) > 1 else 0,
            min_value=min(cleaned_data),
            max_value=max(cleaned_data),
            sample_count=len(cleaned_data),
            outliers_removed=outliers_removed,
            data_quality_score=self._calculate_data_quality_score_from_data(
                original_data, cleaned_data, outliers_removed
            )
        )

    def _calculate_data_quality_score(self, stats: BaselineStats) -> float:
        """Calculate data quality score based on statistics."""
        return self._calculate_data_quality_score_from_stats(stats)

    def _calculate_data_quality_score_from_data(
        self,
        original_data: List[float],
        cleaned_data: List[float],
        outliers_removed: int
    ) -> float:
        """Calculate data quality score from data."""
        if not original_data:
            return 0.0

        score = 1.0

        # Penalize high outlier percentage
        outlier_percentage = outliers_removed / len(original_data)
        score -= min(outlier_percentage * 2, 0.5)  # Max 50% penalty

        # Penalize small sample size
        if len(cleaned_data) < self.config["minimum_samples"] * 2:
            score -= 0.2

        # Penalize high variance
        if len(cleaned_data) > 1:
            cv = stdev(cleaned_data) / mean(cleaned_data) if mean(cleaned_data) > 0 else 0
            if cv > 0.5:  # High coefficient of variation
                score -= 0.3

        return max(0.0, score)

    def _calculate_data_quality_score_from_stats(self, stats: BaselineStats) -> float:
        """Calculate data quality score from baseline stats."""
        if stats.sample_count == 0:
            return 0.0

        score = 1.0

        # Penalize high outlier percentage
        total_samples = stats.sample_count + stats.outliers_removed
        outlier_percentage = stats.outliers_removed / total_samples if total_samples > 0 else 0
        score -= min(outlier_percentage * 2, 0.5)

        # Penalize small sample size
        if stats.sample_count < self.config["minimum_samples"] * 2:
            score -= 0.2

        # Penalize high variance
        if stats.mean_value > 0:
            cv = stats.std_deviation / stats.mean_value
            if cv > 0.5:
                score -= 0.3

        return max(0.0, score)

    def _get_metric_unit(self, metric_name: str) -> str:
        """Get the unit for a metric (this could be enhanced with a mapping)."""
        unit_mapping = {
            "response_time": "ms",
            "throughput": "req/s",
            "memory_usage": "MB",
            "cpu_usage": "%",
            "database_queries": "count"
        }

        # Try to match by metric name
        for key, unit in unit_mapping.items():
            if key in metric_name.lower():
                return unit

        return "units"

    async def _store_baseline(self, baseline: PerformanceBaseline) -> None:
        """Store baseline in database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Create table if it doesn't exist
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS performance_baselines (
                    metric_name TEXT,
                    metric_type TEXT,
                    value REAL NOT NULL,
                    unit TEXT NOT NULL,
                    calculation_method TEXT NOT NULL,
                    sample_size INTEGER NOT NULL,
                    confidence_lower REAL NOT NULL,
                    confidence_upper REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    valid_until TEXT NOT NULL,
                    metadata TEXT,
                    PRIMARY KEY (metric_name, metric_type)
                )
            """)

            cursor.execute("""
                INSERT OR REPLACE INTO performance_baselines
                (metric_name, metric_type, value, unit, calculation_method, sample_size,
                 confidence_lower, confidence_upper, created_at, valid_until, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                baseline.metric_name,
                baseline.metric_type,
                baseline.value,
                baseline.unit,
                baseline.calculation_method.value,
                baseline.sample_size,
                baseline.confidence_interval[0],
                baseline.confidence_interval[1],
                baseline.created_at,
                baseline.valid_until,
                json.dumps(baseline.metadata)
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            self.logger.error(f"Error storing baseline: {e}")

    async def _get_stored_baseline(
        self,
        metric_name: str,
        metric_type: str
    ) -> Optional[PerformanceBaseline]:
        """Get stored baseline from database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT value, unit, calculation_method, sample_size, confidence_lower,
                       confidence_upper, created_at, valid_until, metadata
                FROM performance_baselines
                WHERE metric_name = ? AND metric_type = ?
            """, (metric_name, metric_type))

            row = cursor.fetchone()
            conn.close()

            if row:
                return PerformanceBaseline(
                    metric_name=metric_name,
                    metric_type=metric_type,
                    value=row[0],
                    unit=row[1],
                    calculation_method=BaselineCalculationMethod(row[2]),
                    sample_size=row[3],
                    confidence_interval=(row[4], row[5]),
                    created_at=row[6],
                    valid_until=row[7],
                    metadata=json.loads(row[8]) if row[8] else {}
                )

            return None

        except Exception as e:
            self.logger.error(f"Error getting stored baseline: {e}")
            return None

    def _is_baseline_valid(self, baseline: PerformanceBaseline) -> bool:
        """Check if baseline is still valid."""
        try:
            valid_until = datetime.fromisoformat(baseline.valid_until)
            return datetime.utcnow() < valid_until
        except Exception:
            return False

    async def _get_all_metric_names(self) -> List[str]:
        """Get all metric names from the database."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("SELECT DISTINCT metric_name FROM performance_metrics")
            names = [row[0] for row in cursor.fetchall()]
            conn.close()

            return names

        except Exception as e:
            self.logger.error(f"Error getting metric names: {e}")
            return []

    async def _get_metric_type(self, metric_name: str) -> Optional[str]:
        """Get metric type for a metric name."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT metric_type FROM performance_metrics
                WHERE metric_name = ?
                LIMIT 1
            """, (metric_name,))

            row = cursor.fetchone()
            conn.close()

            return row[0] if row else None

        except Exception as e:
            self.logger.error(f"Error getting metric type: {e}")
            return None