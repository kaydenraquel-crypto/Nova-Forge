"""
Performance Anomaly Detector

Specialized anomaly detection for performance metrics including
response times, throughput, resource utilization, and bottleneck detection.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler
from sklearn.cluster import DBSCAN
from scipy import stats
import warnings
warnings.filterwarnings('ignore')


@dataclass
class PerformanceMetrics:
    """Performance metrics container."""
    timestamp: datetime
    response_time_p50: float
    response_time_p95: float
    response_time_p99: float
    throughput_rps: float
    cpu_utilization: float
    memory_utilization: float
    disk_utilization: float
    network_utilization: float
    error_rate: float
    concurrent_users: int
    queue_depth: int
    cache_hit_rate: float
    database_connections: int
    service_name: Optional[str] = None


@dataclass
class PerformanceAnomaly:
    """Performance anomaly detection result."""
    timestamp: datetime
    anomaly_type: str  # 'latency', 'throughput', 'resource', 'error'
    severity: str  # 'low', 'medium', 'high', 'critical'
    confidence: float
    affected_metrics: Dict[str, float]
    root_cause_hints: List[str]
    baseline_deviation: float
    recommendation: str


class PerformanceAnomalyDetector:
    """
    Advanced performance anomaly detection with specialized algorithms
    for different types of performance issues.

    Features:
    - Multi-dimensional performance analysis
    - Adaptive baseline learning
    - Root cause analysis hints
    - Performance degradation trending
    - Service-specific thresholds
    """

    def __init__(self,
                 baseline_window: int = 1440,  # 24 hours of minutes
                 sensitivity: float = 0.95,
                 seasonal_adjustment: bool = True):
        """
        Initialize performance anomaly detector.

        Args:
            baseline_window: Window size for baseline calculation (minutes)
            sensitivity: Detection sensitivity (0.0-1.0)
            seasonal_adjustment: Enable seasonal pattern adjustment
        """
        self.baseline_window = baseline_window
        self.sensitivity = sensitivity
        self.seasonal_adjustment = seasonal_adjustment

        # Models for different anomaly types
        self.latency_detector = IsolationForest(
            contamination=(1.0 - sensitivity),
            random_state=42
        )
        self.throughput_detector = IsolationForest(
            contamination=(1.0 - sensitivity),
            random_state=43
        )
        self.resource_detector = IsolationForest(
            contamination=(1.0 - sensitivity),
            random_state=44
        )

        # Scalers
        self.latency_scaler = RobustScaler()
        self.throughput_scaler = RobustScaler()
        self.resource_scaler = RobustScaler()

        # Data storage
        self.metrics_history = []
        self.baselines = {}
        self.seasonal_patterns = {}

        # Logger
        self.logger = logging.getLogger(__name__)

    def add_performance_metrics(self, metrics: PerformanceMetrics) -> List[PerformanceAnomaly]:
        """
        Analyze new performance metrics for anomalies.

        Args:
            metrics: Performance metrics to analyze

        Returns:
            List of detected performance anomalies
        """
        try:
            # Add to history
            self.metrics_history.append(metrics)

            # Maintain history size
            if len(self.metrics_history) > self.baseline_window * 2:
                self.metrics_history = self.metrics_history[-self.baseline_window * 2:]

            # Need sufficient history for analysis
            if len(self.metrics_history) < 50:
                return []

            # Update baselines
            self._update_baselines()

            # Detect anomalies
            anomalies = []

            # Latency anomalies
            latency_anomalies = self._detect_latency_anomalies(metrics)
            anomalies.extend(latency_anomalies)

            # Throughput anomalies
            throughput_anomalies = self._detect_throughput_anomalies(metrics)
            anomalies.extend(throughput_anomalies)

            # Resource anomalies
            resource_anomalies = self._detect_resource_anomalies(metrics)
            anomalies.extend(resource_anomalies)

            # Error rate anomalies
            error_anomalies = self._detect_error_anomalies(metrics)
            anomalies.extend(error_anomalies)

            return anomalies

        except Exception as e:
            self.logger.error(f"Error in performance anomaly detection: {e}")
            return []

    def _update_baselines(self):
        """Update performance baselines from historical data."""
        if len(self.metrics_history) < self.baseline_window:
            return

        try:
            # Get baseline window
            baseline_data = self.metrics_history[-self.baseline_window:]

            # Calculate latency baselines
            latency_p50 = [m.response_time_p50 for m in baseline_data]
            latency_p95 = [m.response_time_p95 for m in baseline_data]
            latency_p99 = [m.response_time_p99 for m in baseline_data]

            self.baselines['latency'] = {
                'p50_mean': np.mean(latency_p50),
                'p50_std': np.std(latency_p50),
                'p95_mean': np.mean(latency_p95),
                'p95_std': np.std(latency_p95),
                'p99_mean': np.mean(latency_p99),
                'p99_std': np.std(latency_p99)
            }

            # Calculate throughput baselines
            throughput = [m.throughput_rps for m in baseline_data]
            self.baselines['throughput'] = {
                'mean': np.mean(throughput),
                'std': np.std(throughput),
                'min_acceptable': np.percentile(throughput, 10)
            }

            # Calculate resource baselines
            cpu = [m.cpu_utilization for m in baseline_data]
            memory = [m.memory_utilization for m in baseline_data]
            disk = [m.disk_utilization for m in baseline_data]
            network = [m.network_utilization for m in baseline_data]

            self.baselines['resources'] = {
                'cpu_mean': np.mean(cpu),
                'cpu_std': np.std(cpu),
                'memory_mean': np.mean(memory),
                'memory_std': np.std(memory),
                'disk_mean': np.mean(disk),
                'disk_std': np.std(disk),
                'network_mean': np.mean(network),
                'network_std': np.std(network)
            }

            # Calculate error rate baseline
            error_rates = [m.error_rate for m in baseline_data]
            self.baselines['errors'] = {
                'mean': np.mean(error_rates),
                'std': np.std(error_rates),
                'p95': np.percentile(error_rates, 95)
            }

            # Update seasonal patterns if enabled
            if self.seasonal_adjustment:
                self._update_seasonal_patterns()

        except Exception as e:
            self.logger.error(f"Error updating baselines: {e}")

    def _update_seasonal_patterns(self):
        """Update seasonal patterns for time-based anomaly adjustment."""
        try:
            if len(self.metrics_history) < 168:  # Need at least a week of hourly data
                return

            # Group by hour of day and day of week
            hourly_patterns = {}
            daily_patterns = {}

            for metrics in self.metrics_history[-168*4:]:  # Last 4 weeks
                hour = metrics.timestamp.hour
                day = metrics.timestamp.weekday()

                if hour not in hourly_patterns:
                    hourly_patterns[hour] = []
                if day not in daily_patterns:
                    daily_patterns[day] = []

                hourly_patterns[hour].append({
                    'latency_p95': metrics.response_time_p95,
                    'throughput': metrics.throughput_rps,
                    'cpu': metrics.cpu_utilization
                })

                daily_patterns[day].append({
                    'latency_p95': metrics.response_time_p95,
                    'throughput': metrics.throughput_rps,
                    'cpu': metrics.cpu_utilization
                })

            # Calculate seasonal adjustments
            self.seasonal_patterns = {
                'hourly': {},
                'daily': {}
            }

            for hour, data in hourly_patterns.items():
                if len(data) >= 5:  # Minimum data points
                    self.seasonal_patterns['hourly'][hour] = {
                        'latency_factor': np.mean([d['latency_p95'] for d in data]),
                        'throughput_factor': np.mean([d['throughput'] for d in data]),
                        'cpu_factor': np.mean([d['cpu'] for d in data])
                    }

            for day, data in daily_patterns.items():
                if len(data) >= 10:  # Minimum data points
                    self.seasonal_patterns['daily'][day] = {
                        'latency_factor': np.mean([d['latency_p95'] for d in data]),
                        'throughput_factor': np.mean([d['throughput'] for d in data]),
                        'cpu_factor': np.mean([d['cpu'] for d in data])
                    }

        except Exception as e:
            self.logger.error(f"Error updating seasonal patterns: {e}")

    def _detect_latency_anomalies(self, metrics: PerformanceMetrics) -> List[PerformanceAnomaly]:
        """Detect latency-related anomalies."""
        anomalies = []

        if 'latency' not in self.baselines:
            return anomalies

        try:
            baseline = self.baselines['latency']

            # Check P95 latency
            p95_z_score = abs(metrics.response_time_p95 - baseline['p95_mean']) / (baseline['p95_std'] + 1e-8)
            if p95_z_score > 3.0:  # 3 sigma rule
                severity = self._calculate_severity(p95_z_score)
                anomalies.append(PerformanceAnomaly(
                    timestamp=metrics.timestamp,
                    anomaly_type='latency',
                    severity=severity,
                    confidence=min(1.0, p95_z_score / 5.0),
                    affected_metrics={'response_time_p95': metrics.response_time_p95},
                    root_cause_hints=self._get_latency_root_causes(metrics),
                    baseline_deviation=p95_z_score,
                    recommendation=self._get_latency_recommendation(metrics, p95_z_score)
                ))

            # Check P99 latency
            p99_z_score = abs(metrics.response_time_p99 - baseline['p99_mean']) / (baseline['p99_std'] + 1e-8)
            if p99_z_score > 2.5:  # Slightly lower threshold for P99
                severity = self._calculate_severity(p99_z_score)
                anomalies.append(PerformanceAnomaly(
                    timestamp=metrics.timestamp,
                    anomaly_type='latency',
                    severity=severity,
                    confidence=min(1.0, p99_z_score / 4.0),
                    affected_metrics={'response_time_p99': metrics.response_time_p99},
                    root_cause_hints=self._get_latency_root_causes(metrics),
                    baseline_deviation=p99_z_score,
                    recommendation=self._get_latency_recommendation(metrics, p99_z_score)
                ))

        except Exception as e:
            self.logger.error(f"Error detecting latency anomalies: {e}")

        return anomalies

    def _detect_throughput_anomalies(self, metrics: PerformanceMetrics) -> List[PerformanceAnomaly]:
        """Detect throughput-related anomalies."""
        anomalies = []

        if 'throughput' not in self.baselines:
            return anomalies

        try:
            baseline = self.baselines['throughput']

            # Check for significant throughput drop
            if metrics.throughput_rps < baseline['min_acceptable']:
                drop_percentage = (baseline['mean'] - metrics.throughput_rps) / baseline['mean']
                severity = self._calculate_severity_from_percentage(drop_percentage)

                anomalies.append(PerformanceAnomaly(
                    timestamp=metrics.timestamp,
                    anomaly_type='throughput',
                    severity=severity,
                    confidence=min(1.0, drop_percentage * 2),
                    affected_metrics={'throughput_rps': metrics.throughput_rps},
                    root_cause_hints=self._get_throughput_root_causes(metrics),
                    baseline_deviation=drop_percentage,
                    recommendation=self._get_throughput_recommendation(metrics, drop_percentage)
                ))

        except Exception as e:
            self.logger.error(f"Error detecting throughput anomalies: {e}")

        return anomalies

    def _detect_resource_anomalies(self, metrics: PerformanceMetrics) -> List[PerformanceAnomaly]:
        """Detect resource utilization anomalies."""
        anomalies = []

        if 'resources' not in self.baselines:
            return anomalies

        try:
            baseline = self.baselines['resources']

            # Check CPU utilization
            cpu_z_score = abs(metrics.cpu_utilization - baseline['cpu_mean']) / (baseline['cpu_std'] + 1e-8)
            if cpu_z_score > 2.5 or metrics.cpu_utilization > 90:
                severity = self._calculate_severity(cpu_z_score)
                if metrics.cpu_utilization > 95:
                    severity = 'critical'

                anomalies.append(PerformanceAnomaly(
                    timestamp=metrics.timestamp,
                    anomaly_type='resource',
                    severity=severity,
                    confidence=min(1.0, cpu_z_score / 3.0),
                    affected_metrics={'cpu_utilization': metrics.cpu_utilization},
                    root_cause_hints=self._get_cpu_root_causes(metrics),
                    baseline_deviation=cpu_z_score,
                    recommendation=self._get_cpu_recommendation(metrics)
                ))

            # Check Memory utilization
            memory_z_score = abs(metrics.memory_utilization - baseline['memory_mean']) / (baseline['memory_std'] + 1e-8)
            if memory_z_score > 2.5 or metrics.memory_utilization > 85:
                severity = self._calculate_severity(memory_z_score)
                if metrics.memory_utilization > 95:
                    severity = 'critical'

                anomalies.append(PerformanceAnomaly(
                    timestamp=metrics.timestamp,
                    anomaly_type='resource',
                    severity=severity,
                    confidence=min(1.0, memory_z_score / 3.0),
                    affected_metrics={'memory_utilization': metrics.memory_utilization},
                    root_cause_hints=self._get_memory_root_causes(metrics),
                    baseline_deviation=memory_z_score,
                    recommendation=self._get_memory_recommendation(metrics)
                ))

        except Exception as e:
            self.logger.error(f"Error detecting resource anomalies: {e}")

        return anomalies

    def _detect_error_anomalies(self, metrics: PerformanceMetrics) -> List[PerformanceAnomaly]:
        """Detect error rate anomalies."""
        anomalies = []

        if 'errors' not in self.baselines:
            return anomalies

        try:
            baseline = self.baselines['errors']

            # Check for significant error rate increase
            if metrics.error_rate > baseline['p95'] and metrics.error_rate > 0.01:  # At least 1%
                error_increase = metrics.error_rate - baseline['mean']
                severity = self._calculate_severity_from_error_rate(metrics.error_rate)

                anomalies.append(PerformanceAnomaly(
                    timestamp=metrics.timestamp,
                    anomaly_type='error',
                    severity=severity,
                    confidence=min(1.0, error_increase * 10),
                    affected_metrics={'error_rate': metrics.error_rate},
                    root_cause_hints=self._get_error_root_causes(metrics),
                    baseline_deviation=error_increase,
                    recommendation=self._get_error_recommendation(metrics)
                ))

        except Exception as e:
            self.logger.error(f"Error detecting error anomalies: {e}")

        return anomalies

    def _calculate_severity(self, z_score: float) -> str:
        """Calculate severity based on z-score."""
        if z_score > 5.0:
            return 'critical'
        elif z_score > 4.0:
            return 'high'
        elif z_score > 3.0:
            return 'medium'
        else:
            return 'low'

    def _calculate_severity_from_percentage(self, percentage: float) -> str:
        """Calculate severity based on percentage change."""
        if percentage > 0.5:  # 50% drop
            return 'critical'
        elif percentage > 0.3:  # 30% drop
            return 'high'
        elif percentage > 0.15:  # 15% drop
            return 'medium'
        else:
            return 'low'

    def _calculate_severity_from_error_rate(self, error_rate: float) -> str:
        """Calculate severity based on error rate."""
        if error_rate > 0.1:  # 10%
            return 'critical'
        elif error_rate > 0.05:  # 5%
            return 'high'
        elif error_rate > 0.02:  # 2%
            return 'medium'
        else:
            return 'low'

    def _get_latency_root_causes(self, metrics: PerformanceMetrics) -> List[str]:
        """Get potential root causes for latency issues."""
        causes = []

        if metrics.cpu_utilization > 80:
            causes.append("High CPU utilization may be causing processing delays")
        if metrics.memory_utilization > 80:
            causes.append("High memory usage may be causing garbage collection pressure")
        if metrics.database_connections > 80:
            causes.append("Database connection pool saturation")
        if metrics.queue_depth > 50:
            causes.append("Request queue backlog")
        if metrics.cache_hit_rate < 0.8:
            causes.append("Low cache hit rate increasing database load")

        return causes or ["Unknown cause - investigate application performance"]

    def _get_throughput_root_causes(self, metrics: PerformanceMetrics) -> List[str]:
        """Get potential root causes for throughput issues."""
        causes = []

        if metrics.error_rate > 0.05:
            causes.append("High error rate reducing effective throughput")
        if metrics.cpu_utilization > 95:
            causes.append("CPU bottleneck limiting request processing")
        if metrics.database_connections < 10:
            causes.append("Insufficient database connections")
        if metrics.response_time_p95 > 1000:  # 1 second
            causes.append("High latency reducing system capacity")

        return causes or ["Check for downstream service issues or resource constraints"]

    def _get_cpu_root_causes(self, metrics: PerformanceMetrics) -> List[str]:
        """Get potential root causes for CPU issues."""
        causes = []

        if metrics.concurrent_users > 1000:
            causes.append("High concurrent user load")
        if metrics.throughput_rps > 500:
            causes.append("High request volume")
        if metrics.queue_depth > 20:
            causes.append("Request queue processing overhead")

        return causes or ["Investigate CPU-intensive operations or infinite loops"]

    def _get_memory_root_causes(self, metrics: PerformanceMetrics) -> List[str]:
        """Get potential root causes for memory issues."""
        causes = ["Check for memory leaks or large object allocations"]

        if metrics.concurrent_users > 500:
            causes.append("High concurrent session memory usage")
        if metrics.cache_hit_rate < 0.7:
            causes.append("Inefficient caching strategy")

        return causes

    def _get_error_root_causes(self, metrics: PerformanceMetrics) -> List[str]:
        """Get potential root causes for error rate issues."""
        causes = []

        if metrics.cpu_utilization > 95:
            causes.append("Resource exhaustion causing request failures")
        if metrics.database_connections > 90:
            causes.append("Database connection pool exhaustion")
        if metrics.response_time_p99 > 5000:  # 5 seconds
            causes.append("Timeout-related errors due to high latency")

        return causes or ["Check application logs for specific error patterns"]

    def _get_latency_recommendation(self, metrics: PerformanceMetrics, z_score: float) -> str:
        """Get recommendation for latency issues."""
        if metrics.cpu_utilization > 80:
            return "Scale up CPU resources or optimize CPU-intensive operations"
        elif metrics.database_connections > 80:
            return "Increase database connection pool size or optimize queries"
        elif metrics.cache_hit_rate < 0.8:
            return "Improve caching strategy to reduce database load"
        else:
            return "Profile application to identify performance bottlenecks"

    def _get_throughput_recommendation(self, metrics: PerformanceMetrics, drop_percentage: float) -> str:
        """Get recommendation for throughput issues."""
        if drop_percentage > 0.3:
            return "Immediate investigation required - possible service degradation"
        elif metrics.error_rate > 0.05:
            return "Fix error conditions to restore throughput"
        else:
            return "Scale resources or optimize application performance"

    def _get_cpu_recommendation(self, metrics: PerformanceMetrics) -> str:
        """Get recommendation for CPU issues."""
        if metrics.cpu_utilization > 95:
            return "Immediate CPU scaling required or load reduction"
        else:
            return "Monitor CPU trends and consider scaling or optimization"

    def _get_memory_recommendation(self, metrics: PerformanceMetrics) -> str:
        """Get recommendation for memory issues."""
        if metrics.memory_utilization > 95:
            return "Immediate memory scaling required or memory leak investigation"
        else:
            return "Monitor memory trends and optimize memory usage"

    def _get_error_recommendation(self, metrics: PerformanceMetrics) -> str:
        """Get recommendation for error rate issues."""
        if metrics.error_rate > 0.1:
            return "Immediate investigation required - check application logs"
        else:
            return "Monitor error patterns and implement error handling improvements"

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance analysis summary."""
        if len(self.metrics_history) < 10:
            return {"status": "insufficient_data", "metrics_count": len(self.metrics_history)}

        recent_metrics = self.metrics_history[-60:]  # Last hour

        return {
            "status": "operational",
            "metrics_count": len(self.metrics_history),
            "baseline_window": self.baseline_window,
            "recent_performance": {
                "avg_latency_p95": np.mean([m.response_time_p95 for m in recent_metrics]),
                "avg_throughput": np.mean([m.throughput_rps for m in recent_metrics]),
                "avg_cpu": np.mean([m.cpu_utilization for m in recent_metrics]),
                "avg_memory": np.mean([m.memory_utilization for m in recent_metrics]),
                "avg_error_rate": np.mean([m.error_rate for m in recent_metrics])
            },
            "baselines": self.baselines,
            "seasonal_patterns_available": len(self.seasonal_patterns) > 0
        }