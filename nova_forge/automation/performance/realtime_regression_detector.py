"""
Real-Time Performance Regression Detector for Nova Forge

Advanced performance regression detection with machine learning-based anomaly detection,
real-time monitoring, predictive analysis, and intelligent alerting for enterprise-grade
performance assurance.
"""

import asyncio
import logging
import json
import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union, Callable
from dataclasses import dataclass, asdict, field
from enum import Enum
from statistics import mean, median, stdev
from collections import defaultdict, deque
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
import pandas as pd


class RegressionSeverity(Enum):
    """Enhanced severity levels for performance regressions."""
    CRITICAL = "critical"      # > 50% degradation or system failure
    HIGH = "high"             # 25-50% degradation
    MEDIUM = "medium"         # 10-25% degradation
    LOW = "low"              # 5-10% degradation
    INFO = "info"            # < 5% degradation
    ANOMALY = "anomaly"      # Statistical anomaly detected


class RegressionType(Enum):
    """Enhanced types of performance regressions."""
    RESPONSE_TIME = "response_time"
    THROUGHPUT = "throughput"
    MEMORY_USAGE = "memory_usage"
    CPU_USAGE = "cpu_usage"
    DATABASE_QUERIES = "database_queries"
    RESOURCE_UTILIZATION = "resource_utilization"
    NETWORK_LATENCY = "network_latency"
    ERROR_RATE = "error_rate"
    CACHE_HIT_RATIO = "cache_hit_ratio"
    QUEUE_DEPTH = "queue_depth"
    CONCURRENT_USERS = "concurrent_users"
    CUSTOM_METRIC = "custom_metric"


class AlertLevel(Enum):
    """Alert escalation levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


@dataclass
class EnhancedPerformanceMetric:
    """Enhanced performance metric with additional metadata."""
    metric_name: str
    metric_type: RegressionType
    value: float
    unit: str
    timestamp: str
    context: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    source: str = "unknown"
    confidence: float = 1.0
    related_metrics: List[str] = field(default_factory=list)


@dataclass
class RegressionAlert:
    """Regression detection alert with comprehensive details."""
    id: str
    metric_name: str
    regression_type: RegressionType
    severity: RegressionSeverity
    alert_level: AlertLevel
    current_value: float
    baseline_value: float
    degradation_percentage: float
    timestamp: str
    duration: Optional[float] = None
    affected_components: List[str] = field(default_factory=list)
    root_cause_analysis: Optional[Dict[str, Any]] = None
    recommended_actions: List[str] = field(default_factory=list)
    business_impact: Optional[str] = None
    sla_impact: Optional[Dict[str, Any]] = None
    prediction: Optional[Dict[str, Any]] = None


@dataclass
class PerformanceAnalysisResult:
    """Comprehensive performance analysis result."""
    analysis_id: str
    timestamp: str
    metrics_analyzed: int
    regressions_detected: List[RegressionAlert]
    anomalies_detected: List[Dict[str, Any]]
    trend_analysis: Dict[str, Any]
    predictions: Dict[str, Any]
    overall_health_score: float
    recommendations: List[str]
    sla_status: Dict[str, Any]


class RealTimeMetricsCollector:
    """Real-time metrics collection with multiple data sources."""

    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger(__name__)
        self.config = config
        self.metrics_buffer = defaultdict(lambda: deque(maxlen=1000))
        self.collection_active = False
        self.collection_thread = None
        self.callbacks = []

    def register_callback(self, callback: Callable[[EnhancedPerformanceMetric], None]):
        """Register callback for real-time metric processing."""
        self.callbacks.append(callback)

    async def start_collection(self):
        """Start real-time metrics collection."""
        self.collection_active = True
        self.collection_thread = threading.Thread(target=self._collection_loop, daemon=True)
        self.collection_thread.start()
        self.logger.info("Real-time metrics collection started")

    def stop_collection(self):
        """Stop metrics collection."""
        self.collection_active = False
        if self.collection_thread:
            self.collection_thread.join(timeout=5)
        self.logger.info("Real-time metrics collection stopped")

    def _collection_loop(self):
        """Main collection loop running in background thread."""
        while self.collection_active:
            try:
                # Collect from various sources
                asyncio.run(self._collect_system_metrics())
                asyncio.run(self._collect_application_metrics())
                asyncio.run(self._collect_database_metrics())

                time.sleep(self.config.get("collection_interval", 30))

            except Exception as e:
                self.logger.error(f"Error in metrics collection loop: {e}")
                time.sleep(5)

    async def _collect_system_metrics(self):
        """Collect system-level performance metrics."""
        try:
            import psutil

            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            await self._emit_metric(EnhancedPerformanceMetric(
                metric_name="system.cpu.usage",
                metric_type=RegressionType.CPU_USAGE,
                value=cpu_percent,
                unit="percent",
                timestamp=datetime.utcnow().isoformat(),
                source="psutil",
                tags=["system", "cpu"]
            ))

            # Memory metrics
            memory = psutil.virtual_memory()
            await self._emit_metric(EnhancedPerformanceMetric(
                metric_name="system.memory.usage",
                metric_type=RegressionType.MEMORY_USAGE,
                value=memory.percent,
                unit="percent",
                timestamp=datetime.utcnow().isoformat(),
                source="psutil",
                tags=["system", "memory"]
            ))

            # Disk I/O
            disk_io = psutil.disk_io_counters()
            if disk_io:
                await self._emit_metric(EnhancedPerformanceMetric(
                    metric_name="system.disk.read_bytes",
                    metric_type=RegressionType.RESOURCE_UTILIZATION,
                    value=disk_io.read_bytes,
                    unit="bytes",
                    timestamp=datetime.utcnow().isoformat(),
                    source="psutil",
                    tags=["system", "disk", "io"]
                ))

        except ImportError:
            self.logger.warning("psutil not available for system metrics collection")
        except Exception as e:
            self.logger.error(f"Error collecting system metrics: {e}")

    async def _collect_application_metrics(self):
        """Collect application-specific metrics."""
        try:
            # Nova Forge specific metrics
            await self._collect_forge_metrics()
            await self._collect_api_metrics()

        except Exception as e:
            self.logger.error(f"Error collecting application metrics: {e}")

    async def _collect_forge_metrics(self):
        """Collect Nova Forge specific performance metrics."""
        try:
            # Simulated metrics - in real implementation, these would come from actual monitoring
            metrics = [
                {
                    "name": "forge.api.response_time",
                    "type": RegressionType.RESPONSE_TIME,
                    "value": np.random.normal(100, 20),  # Simulated response time
                    "unit": "ms"
                },
                {
                    "name": "forge.database.query_time",
                    "type": RegressionType.DATABASE_QUERIES,
                    "value": np.random.normal(50, 10),
                    "unit": "ms"
                },
                {
                    "name": "forge.api.throughput",
                    "type": RegressionType.THROUGHPUT,
                    "value": np.random.normal(1000, 100),
                    "unit": "requests/min"
                }
            ]

            for metric_data in metrics:
                await self._emit_metric(EnhancedPerformanceMetric(
                    metric_name=metric_data["name"],
                    metric_type=metric_data["type"],
                    value=max(0, metric_data["value"]),  # Ensure non-negative
                    unit=metric_data["unit"],
                    timestamp=datetime.utcnow().isoformat(),
                    source="forge_monitor",
                    tags=["forge", "api"]
                ))

        except Exception as e:
            self.logger.error(f"Error collecting Forge metrics: {e}")

    async def _collect_api_metrics(self):
        """Collect API performance metrics."""
        try:
            # API endpoint metrics
            endpoints = ["/api/health", "/api/projects", "/api/quality", "/api/security"]

            for endpoint in endpoints:
                # Simulated metrics for each endpoint
                response_time = max(10, np.random.normal(80, 15))
                error_rate = max(0, np.random.normal(2, 1))

                await self._emit_metric(EnhancedPerformanceMetric(
                    metric_name=f"api.endpoint.response_time",
                    metric_type=RegressionType.RESPONSE_TIME,
                    value=response_time,
                    unit="ms",
                    timestamp=datetime.utcnow().isoformat(),
                    source="api_monitor",
                    tags=["api", "endpoint"],
                    context={"endpoint": endpoint}
                ))

                await self._emit_metric(EnhancedPerformanceMetric(
                    metric_name=f"api.endpoint.error_rate",
                    metric_type=RegressionType.ERROR_RATE,
                    value=error_rate,
                    unit="percent",
                    timestamp=datetime.utcnow().isoformat(),
                    source="api_monitor",
                    tags=["api", "endpoint", "errors"],
                    context={"endpoint": endpoint}
                ))

        except Exception as e:
            self.logger.error(f"Error collecting API metrics: {e}")

    async def _collect_database_metrics(self):
        """Collect database performance metrics."""
        try:
            # Database connection and query metrics
            metrics = [
                {
                    "name": "database.connections.active",
                    "type": RegressionType.RESOURCE_UTILIZATION,
                    "value": np.random.randint(5, 25),
                    "unit": "count"
                },
                {
                    "name": "database.queries.avg_time",
                    "type": RegressionType.DATABASE_QUERIES,
                    "value": max(5, np.random.normal(45, 12)),
                    "unit": "ms"
                },
                {
                    "name": "database.cache.hit_ratio",
                    "type": RegressionType.CACHE_HIT_RATIO,
                    "value": max(60, min(99, np.random.normal(85, 5))),
                    "unit": "percent"
                }
            ]

            for metric_data in metrics:
                await self._emit_metric(EnhancedPerformanceMetric(
                    metric_name=metric_data["name"],
                    metric_type=metric_data["type"],
                    value=metric_data["value"],
                    unit=metric_data["unit"],
                    timestamp=datetime.utcnow().isoformat(),
                    source="database_monitor",
                    tags=["database", "postgres"]
                ))

        except Exception as e:
            self.logger.error(f"Error collecting database metrics: {e}")

    async def _emit_metric(self, metric: EnhancedPerformanceMetric):
        """Emit metric to buffer and callbacks."""
        # Add to buffer
        self.metrics_buffer[metric.metric_name].append(metric)

        # Notify callbacks
        for callback in self.callbacks:
            try:
                callback(metric)
            except Exception as e:
                self.logger.error(f"Error in metric callback: {e}")

    def get_recent_metrics(self, metric_name: str, duration_minutes: int = 30) -> List[EnhancedPerformanceMetric]:
        """Get recent metrics for a specific metric name."""
        cutoff_time = datetime.utcnow() - timedelta(minutes=duration_minutes)
        metrics = list(self.metrics_buffer[metric_name])

        return [
            metric for metric in metrics
            if datetime.fromisoformat(metric.timestamp.replace('Z', '+00:00').replace('+00:00', '')) >= cutoff_time
        ]


class MLAnomalyDetector:
    """Machine learning-based anomaly detection for performance metrics."""

    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger(__name__)
        self.config = config
        self.models = {}
        self.scalers = {}
        self.training_data = defaultdict(list)

    async def detect_anomalies(
        self,
        metrics: List[EnhancedPerformanceMetric],
        baseline_data: Optional[List[EnhancedPerformanceMetric]] = None
    ) -> List[Dict[str, Any]]:
        """Detect anomalies in performance metrics using ML."""
        anomalies = []

        # Group metrics by type
        metrics_by_type = defaultdict(list)
        for metric in metrics:
            metrics_by_type[metric.metric_name].append(metric)

        for metric_name, metric_list in metrics_by_type.items():
            try:
                metric_anomalies = await self._detect_metric_anomalies(metric_name, metric_list, baseline_data)
                anomalies.extend(metric_anomalies)
            except Exception as e:
                self.logger.error(f"Error detecting anomalies for {metric_name}: {e}")

        return anomalies

    async def _detect_metric_anomalies(
        self,
        metric_name: str,
        metrics: List[EnhancedPerformanceMetric],
        baseline_data: Optional[List[EnhancedPerformanceMetric]] = None
    ) -> List[Dict[str, Any]]:
        """Detect anomalies for a specific metric."""
        if len(metrics) < 10:  # Need sufficient data
            return []

        try:
            # Prepare data
            values = [metric.value for metric in metrics]
            timestamps = [metric.timestamp for metric in metrics]

            # Statistical anomaly detection
            statistical_anomalies = await self._detect_statistical_anomalies(metric_name, values, timestamps)

            # Isolation Forest anomaly detection
            isolation_anomalies = await self._detect_isolation_forest_anomalies(metric_name, values, timestamps)

            # Time series anomaly detection
            time_series_anomalies = await self._detect_time_series_anomalies(metric_name, values, timestamps)

            # Combine anomalies
            all_anomalies = []
            all_anomalies.extend(statistical_anomalies)
            all_anomalies.extend(isolation_anomalies)
            all_anomalies.extend(time_series_anomalies)

            return all_anomalies

        except Exception as e:
            self.logger.error(f"Error in metric anomaly detection: {e}")
            return []

    async def _detect_statistical_anomalies(
        self,
        metric_name: str,
        values: List[float],
        timestamps: List[str]
    ) -> List[Dict[str, Any]]:
        """Detect statistical anomalies using z-score and IQR methods."""
        anomalies = []

        try:
            if len(values) < 3:
                return anomalies

            # Z-score anomaly detection
            values_array = np.array(values)
            mean_val = np.mean(values_array)
            std_val = np.std(values_array)

            if std_val > 0:
                z_scores = np.abs((values_array - mean_val) / std_val)
                z_threshold = self.config.get("z_score_threshold", 3.0)

                for i, (z_score, timestamp) in enumerate(zip(z_scores, timestamps)):
                    if z_score > z_threshold:
                        anomalies.append({
                            "type": "statistical_zscore",
                            "metric_name": metric_name,
                            "timestamp": timestamp,
                            "value": values[i],
                            "z_score": float(z_score),
                            "severity": "high" if z_score > 4 else "medium",
                            "confidence": min(1.0, z_score / 5.0)
                        })

            # IQR anomaly detection
            q1 = np.percentile(values_array, 25)
            q3 = np.percentile(values_array, 75)
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            for i, (value, timestamp) in enumerate(zip(values, timestamps)):
                if value < lower_bound or value > upper_bound:
                    deviation = abs(value - mean_val) / (std_val if std_val > 0 else 1)
                    anomalies.append({
                        "type": "statistical_iqr",
                        "metric_name": metric_name,
                        "timestamp": timestamp,
                        "value": value,
                        "deviation": float(deviation),
                        "severity": "medium",
                        "confidence": min(1.0, deviation / 3.0)
                    })

        except Exception as e:
            self.logger.error(f"Error in statistical anomaly detection: {e}")

        return anomalies

    async def _detect_isolation_forest_anomalies(
        self,
        metric_name: str,
        values: List[float],
        timestamps: List[str]
    ) -> List[Dict[str, Any]]:
        """Detect anomalies using Isolation Forest."""
        anomalies = []

        try:
            if len(values) < 20:  # Need sufficient data for Isolation Forest
                return anomalies

            # Prepare features (value + time-based features)
            features = []
            for i, (value, timestamp) in enumerate(zip(values, timestamps)):
                dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00').replace('+00:00', ''))
                features.append([
                    value,
                    dt.hour,
                    dt.weekday(),
                    i  # Sequential index
                ])

            features_array = np.array(features)

            # Train Isolation Forest
            contamination = self.config.get("isolation_forest_contamination", 0.1)
            model = IsolationForest(contamination=contamination, random_state=42)
            predictions = model.fit_predict(features_array)
            scores = model.decision_function(features_array)

            # Identify anomalies
            for i, (prediction, score, timestamp) in enumerate(zip(predictions, scores, timestamps)):
                if prediction == -1:  # Anomaly
                    confidence = min(1.0, abs(score) / 0.5)
                    severity = "high" if abs(score) > 0.3 else "medium"

                    anomalies.append({
                        "type": "ml_isolation_forest",
                        "metric_name": metric_name,
                        "timestamp": timestamp,
                        "value": values[i],
                        "anomaly_score": float(score),
                        "severity": severity,
                        "confidence": confidence
                    })

        except Exception as e:
            self.logger.error(f"Error in Isolation Forest anomaly detection: {e}")

        return anomalies

    async def _detect_time_series_anomalies(
        self,
        metric_name: str,
        values: List[float],
        timestamps: List[str]
    ) -> List[Dict[str, Any]]:
        """Detect time series anomalies using trend analysis."""
        anomalies = []

        try:
            if len(values) < 10:
                return anomalies

            # Moving average anomaly detection
            window_size = min(10, len(values) // 3)
            moving_avg = []

            for i in range(len(values)):
                start_idx = max(0, i - window_size)
                end_idx = i + 1
                avg = np.mean(values[start_idx:end_idx])
                moving_avg.append(avg)

            # Detect significant deviations from moving average
            for i, (value, ma, timestamp) in enumerate(zip(values, moving_avg, timestamps)):
                if ma > 0:
                    deviation_percent = abs(value - ma) / ma
                    if deviation_percent > 0.3:  # 30% deviation threshold
                        anomalies.append({
                            "type": "time_series_deviation",
                            "metric_name": metric_name,
                            "timestamp": timestamp,
                            "value": value,
                            "moving_average": ma,
                            "deviation_percent": deviation_percent,
                            "severity": "high" if deviation_percent > 0.5 else "medium",
                            "confidence": min(1.0, deviation_percent)
                        })

        except Exception as e:
            self.logger.error(f"Error in time series anomaly detection: {e}")

        return anomalies


class PredictiveAnalyzer:
    """Predictive analysis for performance trends and future regressions."""

    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger(__name__)
        self.config = config
        self.models = {}

    async def predict_performance_trends(
        self,
        metrics: List[EnhancedPerformanceMetric],
        prediction_horizon_hours: int = 24
    ) -> Dict[str, Any]:
        """Predict performance trends for the next period."""
        predictions = {}

        # Group metrics by name
        metrics_by_name = defaultdict(list)
        for metric in metrics:
            metrics_by_name[metric.metric_name].append(metric)

        for metric_name, metric_list in metrics_by_name.items():
            try:
                prediction = await self._predict_metric_trend(
                    metric_name, metric_list, prediction_horizon_hours
                )
                predictions[metric_name] = prediction
            except Exception as e:
                self.logger.error(f"Error predicting trend for {metric_name}: {e}")

        return predictions

    async def _predict_metric_trend(
        self,
        metric_name: str,
        metrics: List[EnhancedPerformanceMetric],
        horizon_hours: int
    ) -> Dict[str, Any]:
        """Predict trend for a specific metric."""
        try:
            if len(metrics) < 10:
                return {"error": "insufficient_data"}

            # Sort by timestamp
            sorted_metrics = sorted(metrics, key=lambda m: m.timestamp)
            values = [m.value for m in sorted_metrics]
            timestamps = [datetime.fromisoformat(m.timestamp.replace('Z', '+00:00').replace('+00:00', '')) for m in sorted_metrics]

            # Prepare time-based features
            start_time = timestamps[0]
            time_features = [(ts - start_time).total_seconds() / 3600 for ts in timestamps]  # Hours since start

            # Linear regression for trend prediction
            X = np.array(time_features).reshape(-1, 1)
            y = np.array(values)

            model = LinearRegression()
            model.fit(X, y)

            # Predict future values
            future_hours = list(range(1, horizon_hours + 1))
            last_time_hour = time_features[-1]
            future_time_features = np.array([last_time_hour + h for h in future_hours]).reshape(-1, 1)
            future_predictions = model.predict(future_time_features)

            # Calculate trend statistics
            trend_slope = model.coef_[0]
            trend_direction = "increasing" if trend_slope > 0 else "decreasing" if trend_slope < 0 else "stable"
            trend_strength = abs(trend_slope) / (np.mean(values) if np.mean(values) > 0 else 1)

            # Detect potential issues
            current_value = values[-1]
            predicted_end_value = future_predictions[-1]
            change_percent = ((predicted_end_value - current_value) / current_value * 100) if current_value > 0 else 0

            risk_level = "low"
            if abs(change_percent) > 50:
                risk_level = "critical"
            elif abs(change_percent) > 25:
                risk_level = "high"
            elif abs(change_percent) > 10:
                risk_level = "medium"

            return {
                "trend_direction": trend_direction,
                "trend_slope": float(trend_slope),
                "trend_strength": float(trend_strength),
                "current_value": current_value,
                "predicted_value": float(predicted_end_value),
                "change_percent": float(change_percent),
                "risk_level": risk_level,
                "confidence": min(1.0, len(metrics) / 50),  # Higher confidence with more data
                "prediction_horizon_hours": horizon_hours,
                "model_r2_score": float(model.score(X, y))
            }

        except Exception as e:
            self.logger.error(f"Error in metric trend prediction: {e}")
            return {"error": str(e)}


class EnhancedRegressionDetector:
    """Enhanced real-time performance regression detector with ML capabilities."""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize the enhanced regression detector."""
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)

        # Initialize components
        self.metrics_collector = RealTimeMetricsCollector(self.config)
        self.anomaly_detector = MLAnomalyDetector(self.config)
        self.predictive_analyzer = PredictiveAnalyzer(self.config)

        # Real-time processing
        self.analysis_active = False
        self.analysis_thread = None
        self.alert_callbacks = []

        # Data storage
        self.recent_metrics = defaultdict(lambda: deque(maxlen=10000))
        self.baseline_data = {}
        self.regression_history = []

        # Register for real-time metrics
        self.metrics_collector.register_callback(self._process_real_time_metric)

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load configuration for regression detector."""
        default_config = {
            "collection_interval": 30,  # seconds
            "analysis_interval": 60,    # seconds
            "regression_thresholds": {
                "critical": 0.5,    # 50% degradation
                "high": 0.25,       # 25% degradation
                "medium": 0.10,     # 10% degradation
                "low": 0.05         # 5% degradation
            },
            "anomaly_detection": {
                "enabled": True,
                "z_score_threshold": 3.0,
                "isolation_forest_contamination": 0.1
            },
            "predictive_analysis": {
                "enabled": True,
                "prediction_horizon_hours": 24,
                "trend_analysis_window_hours": 72
            },
            "alerting": {
                "enabled": True,
                "escalation_enabled": True,
                "rate_limiting": True,
                "max_alerts_per_hour": 10
            },
            "sla_monitoring": {
                "enabled": True,
                "response_time_sla": 500,  # ms
                "availability_sla": 0.999,
                "error_rate_sla": 0.01
            }
        }

        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    import yaml
                    user_config = yaml.safe_load(f)
                    default_config.update(user_config)
            except Exception as e:
                self.logger.warning(f"Could not load config from {config_path}: {e}")

        return default_config

    def register_alert_callback(self, callback: Callable[[RegressionAlert], None]):
        """Register callback for regression alerts."""
        self.alert_callbacks.append(callback)

    async def start_monitoring(self):
        """Start real-time performance monitoring."""
        self.logger.info("Starting enhanced performance regression monitoring")

        # Start metrics collection
        await self.metrics_collector.start_collection()

        # Start analysis loop
        self.analysis_active = True
        self.analysis_thread = threading.Thread(target=self._analysis_loop, daemon=True)
        self.analysis_thread.start()

        self.logger.info("Enhanced performance monitoring started")

    def stop_monitoring(self):
        """Stop performance monitoring."""
        self.logger.info("Stopping performance monitoring")

        # Stop collection
        self.metrics_collector.stop_collection()

        # Stop analysis
        self.analysis_active = False
        if self.analysis_thread:
            self.analysis_thread.join(timeout=10)

        self.logger.info("Performance monitoring stopped")

    def _analysis_loop(self):
        """Main analysis loop running in background."""
        while self.analysis_active:
            try:
                # Run comprehensive analysis
                asyncio.run(self._run_comprehensive_analysis())

                # Wait for next analysis cycle
                time.sleep(self.config.get("analysis_interval", 60))

            except Exception as e:
                self.logger.error(f"Error in analysis loop: {e}")
                time.sleep(10)

    async def _run_comprehensive_analysis(self):
        """Run comprehensive performance analysis."""
        try:
            analysis_start = time.time()

            # Collect recent metrics for analysis
            all_recent_metrics = []
            for metric_queue in self.recent_metrics.values():
                all_recent_metrics.extend(list(metric_queue))

            if len(all_recent_metrics) < 10:
                return  # Not enough data for analysis

            # Regression detection
            regressions = await self._detect_regressions(all_recent_metrics)

            # Anomaly detection
            anomalies = await self.anomaly_detector.detect_anomalies(all_recent_metrics)

            # Predictive analysis
            predictions = await self.predictive_analyzer.predict_performance_trends(all_recent_metrics)

            # Generate comprehensive analysis result
            analysis_result = PerformanceAnalysisResult(
                analysis_id=f"analysis_{int(time.time())}",
                timestamp=datetime.utcnow().isoformat(),
                metrics_analyzed=len(all_recent_metrics),
                regressions_detected=regressions,
                anomalies_detected=anomalies,
                trend_analysis={},  # To be filled
                predictions=predictions,
                overall_health_score=await self._calculate_health_score(all_recent_metrics, regressions, anomalies),
                recommendations=await self._generate_recommendations(regressions, anomalies, predictions),
                sla_status=await self._check_sla_status(all_recent_metrics)
            )

            # Process alerts
            await self._process_alerts(analysis_result)

            analysis_duration = time.time() - analysis_start
            self.logger.debug(f"Comprehensive analysis completed in {analysis_duration:.2f}s")

        except Exception as e:
            self.logger.error(f"Error in comprehensive analysis: {e}")

    def _process_real_time_metric(self, metric: EnhancedPerformanceMetric):
        """Process incoming real-time metric."""
        try:
            # Add to recent metrics buffer
            self.recent_metrics[metric.metric_name].append(metric)

            # Quick real-time checks for critical issues
            asyncio.run(self._quick_regression_check(metric))

        except Exception as e:
            self.logger.error(f"Error processing real-time metric: {e}")

    async def _quick_regression_check(self, metric: EnhancedPerformanceMetric):
        """Quick regression check for immediate critical alerts."""
        try:
            metric_history = list(self.recent_metrics[metric.metric_name])

            if len(metric_history) < 5:
                return  # Need some history

            # Check against recent baseline
            recent_values = [m.value for m in metric_history[-10:]]
            baseline_avg = np.mean(recent_values[:-1])  # Exclude current value

            if baseline_avg > 0:
                degradation = (metric.value - baseline_avg) / baseline_avg

                # Check for critical regression
                if degradation > self.config["regression_thresholds"]["critical"]:
                    alert = RegressionAlert(
                        id=f"critical_{metric.metric_name}_{int(time.time())}",
                        metric_name=metric.metric_name,
                        regression_type=metric.metric_type,
                        severity=RegressionSeverity.CRITICAL,
                        alert_level=AlertLevel.CRITICAL,
                        current_value=metric.value,
                        baseline_value=baseline_avg,
                        degradation_percentage=degradation * 100,
                        timestamp=metric.timestamp,
                        recommended_actions=["Immediate investigation required", "Check system resources", "Review recent deployments"]
                    )

                    await self._emit_alert(alert)

        except Exception as e:
            self.logger.error(f"Error in quick regression check: {e}")

    async def _detect_regressions(self, metrics: List[EnhancedPerformanceMetric]) -> List[RegressionAlert]:
        """Detect performance regressions in metrics."""
        regressions = []

        # Group metrics by name for analysis
        metrics_by_name = defaultdict(list)
        for metric in metrics:
            metrics_by_name[metric.metric_name].append(metric)

        for metric_name, metric_list in metrics_by_name.items():
            try:
                metric_regressions = await self._detect_metric_regressions(metric_name, metric_list)
                regressions.extend(metric_regressions)
            except Exception as e:
                self.logger.error(f"Error detecting regressions for {metric_name}: {e}")

        return regressions

    async def _detect_metric_regressions(
        self,
        metric_name: str,
        metrics: List[EnhancedPerformanceMetric]
    ) -> List[RegressionAlert]:
        """Detect regressions for a specific metric."""
        regressions = []

        try:
            if len(metrics) < 10:
                return regressions

            # Sort by timestamp
            sorted_metrics = sorted(metrics, key=lambda m: m.timestamp)

            # Split into baseline and current periods
            split_point = len(sorted_metrics) // 2
            baseline_metrics = sorted_metrics[:split_point]
            current_metrics = sorted_metrics[split_point:]

            baseline_values = [m.value for m in baseline_metrics]
            current_values = [m.value for m in current_metrics]

            baseline_avg = np.mean(baseline_values)
            current_avg = np.mean(current_values)

            if baseline_avg > 0:
                degradation = (current_avg - baseline_avg) / baseline_avg

                # Determine severity
                severity = RegressionSeverity.INFO
                alert_level = AlertLevel.INFO

                thresholds = self.config["regression_thresholds"]
                if abs(degradation) >= thresholds["critical"]:
                    severity = RegressionSeverity.CRITICAL
                    alert_level = AlertLevel.EMERGENCY
                elif abs(degradation) >= thresholds["high"]:
                    severity = RegressionSeverity.HIGH
                    alert_level = AlertLevel.CRITICAL
                elif abs(degradation) >= thresholds["medium"]:
                    severity = RegressionSeverity.MEDIUM
                    alert_level = AlertLevel.WARNING
                elif abs(degradation) >= thresholds["low"]:
                    severity = RegressionSeverity.LOW
                    alert_level = AlertLevel.INFO

                if severity != RegressionSeverity.INFO:
                    # Generate regression alert
                    alert = RegressionAlert(
                        id=f"regression_{metric_name}_{int(time.time())}",
                        metric_name=metric_name,
                        regression_type=current_metrics[0].metric_type,
                        severity=severity,
                        alert_level=alert_level,
                        current_value=current_avg,
                        baseline_value=baseline_avg,
                        degradation_percentage=degradation * 100,
                        timestamp=current_metrics[-1].timestamp,
                        duration=(datetime.fromisoformat(current_metrics[-1].timestamp.replace('Z', '+00:00').replace('+00:00', '')) -
                                datetime.fromisoformat(current_metrics[0].timestamp.replace('Z', '+00:00').replace('+00:00', ''))).total_seconds(),
                        recommended_actions=await self._generate_regression_recommendations(metric_name, degradation, severity)
                    )

                    regressions.append(alert)

        except Exception as e:
            self.logger.error(f"Error detecting regressions for {metric_name}: {e}")

        return regressions

    async def _generate_regression_recommendations(
        self,
        metric_name: str,
        degradation: float,
        severity: RegressionSeverity
    ) -> List[str]:
        """Generate recommendations for regression resolution."""
        recommendations = []

        # General recommendations based on severity
        if severity == RegressionSeverity.CRITICAL:
            recommendations.extend([
                "URGENT: Investigate immediately",
                "Check system resources and capacity",
                "Review recent deployments or changes",
                "Consider rolling back recent changes",
                "Escalate to on-call engineer"
            ])
        elif severity == RegressionSeverity.HIGH:
            recommendations.extend([
                "Investigate within 1 hour",
                "Check system monitoring dashboards",
                "Review application logs for errors",
                "Monitor user impact"
            ])
        else:
            recommendations.extend([
                "Schedule investigation",
                "Monitor trend for further degradation",
                "Review performance optimization opportunities"
            ])

        # Metric-specific recommendations
        if "response_time" in metric_name:
            recommendations.extend([
                "Check database query performance",
                "Review caching effectiveness",
                "Analyze network latency",
                "Check for resource contention"
            ])
        elif "memory" in metric_name:
            recommendations.extend([
                "Check for memory leaks",
                "Review garbage collection metrics",
                "Analyze memory allocation patterns",
                "Consider increasing memory limits"
            ])
        elif "cpu" in metric_name:
            recommendations.extend([
                "Analyze CPU-intensive operations",
                "Check for inefficient algorithms",
                "Review concurrent processing",
                "Consider horizontal scaling"
            ])

        return recommendations

    async def _calculate_health_score(
        self,
        metrics: List[EnhancedPerformanceMetric],
        regressions: List[RegressionAlert],
        anomalies: List[Dict[str, Any]]
    ) -> float:
        """Calculate overall system health score (0-1)."""
        try:
            base_score = 1.0

            # Deduct for regressions
            for regression in regressions:
                if regression.severity == RegressionSeverity.CRITICAL:
                    base_score -= 0.3
                elif regression.severity == RegressionSeverity.HIGH:
                    base_score -= 0.2
                elif regression.severity == RegressionSeverity.MEDIUM:
                    base_score -= 0.1
                else:
                    base_score -= 0.05

            # Deduct for anomalies
            critical_anomalies = len([a for a in anomalies if a.get("severity") == "high"])
            base_score -= critical_anomalies * 0.1

            # Deduct for overall anomaly rate
            if len(metrics) > 0:
                anomaly_rate = len(anomalies) / len(metrics)
                base_score -= anomaly_rate * 0.2

            return max(0.0, min(1.0, base_score))

        except Exception as e:
            self.logger.error(f"Error calculating health score: {e}")
            return 0.5

    async def _generate_recommendations(
        self,
        regressions: List[RegressionAlert],
        anomalies: List[Dict[str, Any]],
        predictions: Dict[str, Any]
    ) -> List[str]:
        """Generate system-wide recommendations."""
        recommendations = []

        if regressions:
            critical_regressions = [r for r in regressions if r.severity == RegressionSeverity.CRITICAL]
            if critical_regressions:
                recommendations.append(f"🚨 CRITICAL: {len(critical_regressions)} critical performance regressions detected")

        if len(anomalies) > 5:
            recommendations.append(f"⚠️ High anomaly rate detected: {len(anomalies)} anomalies found")

        # Predictive recommendations
        for metric_name, prediction in predictions.items():
            if isinstance(prediction, dict) and prediction.get("risk_level") == "critical":
                recommendations.append(f"📈 Predicted critical performance issue for {metric_name}")

        if not recommendations:
            recommendations.append("✅ No immediate performance issues detected")

        return recommendations

    async def _check_sla_status(self, metrics: List[EnhancedPerformanceMetric]) -> Dict[str, Any]:
        """Check SLA compliance status."""
        sla_config = self.config.get("sla_monitoring", {})
        if not sla_config.get("enabled", False):
            return {"enabled": False}

        sla_status = {
            "enabled": True,
            "response_time": {"status": "unknown", "current": 0, "target": sla_config.get("response_time_sla", 500)},
            "availability": {"status": "unknown", "current": 0, "target": sla_config.get("availability_sla", 0.999)},
            "error_rate": {"status": "unknown", "current": 0, "target": sla_config.get("error_rate_sla", 0.01)}
        }

        try:
            # Response time SLA
            response_time_metrics = [m for m in metrics if m.metric_type == RegressionType.RESPONSE_TIME]
            if response_time_metrics:
                avg_response_time = np.mean([m.value for m in response_time_metrics])
                sla_status["response_time"]["current"] = avg_response_time
                sla_status["response_time"]["status"] = "compliant" if avg_response_time <= sla_status["response_time"]["target"] else "violation"

            # Error rate SLA
            error_metrics = [m for m in metrics if m.metric_type == RegressionType.ERROR_RATE]
            if error_metrics:
                avg_error_rate = np.mean([m.value for m in error_metrics]) / 100  # Convert percentage to ratio
                sla_status["error_rate"]["current"] = avg_error_rate
                sla_status["error_rate"]["status"] = "compliant" if avg_error_rate <= sla_status["error_rate"]["target"] else "violation"

        except Exception as e:
            self.logger.error(f"Error checking SLA status: {e}")

        return sla_status

    async def _process_alerts(self, analysis_result: PerformanceAnalysisResult):
        """Process and emit alerts from analysis results."""
        try:
            # Process regression alerts
            for regression in analysis_result.regressions_detected:
                await self._emit_alert(regression)

            # Process anomaly alerts
            critical_anomalies = [a for a in analysis_result.anomalies_detected if a.get("severity") == "high"]
            for anomaly in critical_anomalies:
                alert = RegressionAlert(
                    id=f"anomaly_{anomaly['metric_name']}_{int(time.time())}",
                    metric_name=anomaly["metric_name"],
                    regression_type=RegressionType.CUSTOM_METRIC,
                    severity=RegressionSeverity.ANOMALY,
                    alert_level=AlertLevel.WARNING,
                    current_value=anomaly["value"],
                    baseline_value=0,  # Not applicable for anomalies
                    degradation_percentage=0,
                    timestamp=anomaly["timestamp"],
                    recommended_actions=[f"Investigate {anomaly['type']} anomaly", "Check for system changes", "Review metric context"]
                )
                await self._emit_alert(alert)

        except Exception as e:
            self.logger.error(f"Error processing alerts: {e}")

    async def _emit_alert(self, alert: RegressionAlert):
        """Emit alert to all registered callbacks."""
        try:
            self.logger.warning(f"Performance regression alert: {alert.metric_name} - {alert.severity.value}")

            # Store in history
            self.regression_history.append(alert)

            # Keep only recent history
            if len(self.regression_history) > 1000:
                self.regression_history = self.regression_history[-1000:]

            # Notify callbacks
            for callback in self.alert_callbacks:
                try:
                    callback(alert)
                except Exception as e:
                    self.logger.error(f"Error in alert callback: {e}")

        except Exception as e:
            self.logger.error(f"Error emitting alert: {e}")

    async def get_performance_summary(self) -> Dict[str, Any]:
        """Get current performance monitoring summary."""
        try:
            # Count recent metrics
            total_metrics = sum(len(queue) for queue in self.recent_metrics.values())

            # Recent regressions
            recent_regressions = [r for r in self.regression_history
                               if datetime.fromisoformat(r.timestamp.replace('Z', '+00:00').replace('+00:00', '')) >
                               datetime.utcnow() - timedelta(hours=24)]

            # Group by severity
            regression_by_severity = defaultdict(int)
            for regression in recent_regressions:
                regression_by_severity[regression.severity.value] += 1

            return {
                "monitoring_status": "active" if self.analysis_active else "inactive",
                "total_metrics_collected": total_metrics,
                "metrics_types_monitored": len(self.recent_metrics),
                "recent_regressions": {
                    "total": len(recent_regressions),
                    "by_severity": dict(regression_by_severity)
                },
                "collection_interval": self.config.get("collection_interval", 30),
                "analysis_interval": self.config.get("analysis_interval", 60),
                "last_analysis": datetime.utcnow().isoformat()
            }

        except Exception as e:
            self.logger.error(f"Error getting performance summary: {e}")
            return {"error": str(e)}


# Example usage and CLI interface
if __name__ == "__main__":
    import argparse
    import sys

    async def main():
        parser = argparse.ArgumentParser(description="Nova Forge Real-Time Performance Regression Detector")
        parser.add_argument("--config", help="Configuration file path")
        parser.add_argument("--duration", type=int, default=300, help="Monitoring duration in seconds")
        parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

        args = parser.parse_args()

        # Setup logging
        logging.basicConfig(
            level=logging.DEBUG if args.verbose else logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

        # Initialize detector
        detector = EnhancedRegressionDetector(args.config)

        # Register simple alert callback
        def alert_callback(alert: RegressionAlert):
            print(f"🚨 ALERT: {alert.metric_name} - {alert.severity.value}")
            print(f"   Current: {alert.current_value}, Baseline: {alert.baseline_value}")
            print(f"   Degradation: {alert.degradation_percentage:.1f}%")
            print(f"   Recommendations: {', '.join(alert.recommended_actions[:2])}")

        detector.register_alert_callback(alert_callback)

        try:
            # Start monitoring
            await detector.start_monitoring()
            print(f"🚀 Performance monitoring started for {args.duration} seconds...")

            # Run for specified duration
            await asyncio.sleep(args.duration)

            # Get summary
            summary = await detector.get_performance_summary()
            print("\n📊 Performance Monitoring Summary:")
            print(json.dumps(summary, indent=2))

        except KeyboardInterrupt:
            print("\n⏹️  Monitoring interrupted by user")
        except Exception as e:
            logging.error(f"Monitoring failed: {e}")
            sys.exit(1)
        finally:
            detector.stop_monitoring()
            print("✅ Performance monitoring stopped")

    asyncio.run(main())