"""
Testing Metrics Monitoring with Failure Alerting and Trend Analysis for Nova Forge.

This module provides comprehensive testing metrics collection, monitoring,
alerting, and trend analysis capabilities for continuous quality insights.
"""

import asyncio
import json
import logging
import statistics
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Callable, Union, Tuple

import aiofiles
import aiohttp
import numpy as np
import pandas as pd
from prometheus_client import Counter, Histogram, Gauge, start_http_server
from prometheus_client.core import CollectorRegistry


class MetricType(Enum):
    """Types of test metrics."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class TrendDirection(Enum):
    """Trend direction indicators."""
    IMPROVING = "improving"
    STABLE = "stable"
    DEGRADING = "degrading"
    UNKNOWN = "unknown"


@dataclass
class TestMetric:
    """Individual test metric."""
    name: str
    metric_type: MetricType
    value: float
    timestamp: datetime
    labels: Dict[str, str] = None
    description: str = ""
    unit: str = ""

    def __post_init__(self):
        if self.labels is None:
            self.labels = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'name': self.name,
            'metric_type': self.metric_type.value,
            'value': self.value,
            'timestamp': self.timestamp.isoformat(),
            'labels': self.labels,
            'description': self.description,
            'unit': self.unit
        }


@dataclass
class Alert:
    """Test metric alert."""
    alert_id: str
    metric_name: str
    severity: AlertSeverity
    message: str
    threshold_value: float
    actual_value: float
    triggered_at: datetime
    resolved_at: Optional[datetime] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    @property
    def is_active(self) -> bool:
        """Check if alert is still active."""
        return self.resolved_at is None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'alert_id': self.alert_id,
            'metric_name': self.metric_name,
            'severity': self.severity.value,
            'message': self.message,
            'threshold_value': self.threshold_value,
            'actual_value': self.actual_value,
            'triggered_at': self.triggered_at.isoformat(),
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'is_active': self.is_active,
            'metadata': self.metadata
        }


@dataclass
class TrendAnalysis:
    """Trend analysis result."""
    metric_name: str
    direction: TrendDirection
    slope: float
    confidence: float
    period_days: int
    data_points: int
    start_value: float
    end_value: float
    percentage_change: float
    analysis_timestamp: datetime
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'metric_name': self.metric_name,
            'direction': self.direction.value,
            'slope': self.slope,
            'confidence': self.confidence,
            'period_days': self.period_days,
            'data_points': self.data_points,
            'start_value': self.start_value,
            'end_value': self.end_value,
            'percentage_change': self.percentage_change,
            'analysis_timestamp': self.analysis_timestamp.isoformat(),
            'metadata': self.metadata
        }


@dataclass
class AlertRule:
    """Rule for triggering alerts."""
    rule_id: str
    metric_name: str
    condition: str  # "greater_than", "less_than", "equals", "not_equals"
    threshold: float
    severity: AlertSeverity
    message_template: str
    cooldown_minutes: int = 60
    enabled: bool = True
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def evaluate(self, metric_value: float) -> bool:
        """Evaluate if metric value triggers this rule."""
        if not self.enabled:
            return False

        if self.condition == "greater_than":
            return metric_value > self.threshold
        elif self.condition == "less_than":
            return metric_value < self.threshold
        elif self.condition == "equals":
            return abs(metric_value - self.threshold) < 0.001
        elif self.condition == "not_equals":
            return abs(metric_value - self.threshold) >= 0.001
        else:
            return False

    def format_message(self, metric_value: float) -> str:
        """Format alert message."""
        return self.message_template.format(
            metric_name=self.metric_name,
            threshold=self.threshold,
            value=metric_value,
            condition=self.condition
        )


class MetricsCollector:
    """Collects and stores test metrics."""

    def __init__(self, storage_path: Path = Path("test_metrics")):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.metrics: List[TestMetric] = []
        self.prometheus_metrics: Dict[str, Any] = {}
        self.registry = CollectorRegistry()

    def record_metric(self, metric: TestMetric):
        """Record a test metric."""
        self.metrics.append(metric)

        # Also record in Prometheus format
        self._record_prometheus_metric(metric)

    def _record_prometheus_metric(self, metric: TestMetric):
        """Record metric in Prometheus format."""
        metric_key = f"{metric.name}_{metric.metric_type.value}"

        if metric_key not in self.prometheus_metrics:
            if metric.metric_type == MetricType.COUNTER:
                self.prometheus_metrics[metric_key] = Counter(
                    metric.name,
                    metric.description,
                    labelnames=list(metric.labels.keys()),
                    registry=self.registry
                )
            elif metric.metric_type == MetricType.GAUGE:
                self.prometheus_metrics[metric_key] = Gauge(
                    metric.name,
                    metric.description,
                    labelnames=list(metric.labels.keys()),
                    registry=self.registry
                )
            elif metric.metric_type == MetricType.HISTOGRAM:
                self.prometheus_metrics[metric_key] = Histogram(
                    metric.name,
                    metric.description,
                    labelnames=list(metric.labels.keys()),
                    registry=self.registry
                )

        prometheus_metric = self.prometheus_metrics[metric_key]

        if metric.labels:
            if metric.metric_type == MetricType.COUNTER:
                prometheus_metric.labels(**metric.labels).inc(metric.value)
            elif metric.metric_type == MetricType.GAUGE:
                prometheus_metric.labels(**metric.labels).set(metric.value)
            elif metric.metric_type == MetricType.HISTOGRAM:
                prometheus_metric.labels(**metric.labels).observe(metric.value)
        else:
            if metric.metric_type == MetricType.COUNTER:
                prometheus_metric.inc(metric.value)
            elif metric.metric_type == MetricType.GAUGE:
                prometheus_metric.set(metric.value)
            elif metric.metric_type == MetricType.HISTOGRAM:
                prometheus_metric.observe(metric.value)

    def get_metrics(self, metric_name: str = None, start_time: datetime = None,
                   end_time: datetime = None) -> List[TestMetric]:
        """Get metrics with optional filtering."""
        filtered_metrics = self.metrics

        if metric_name:
            filtered_metrics = [m for m in filtered_metrics if m.name == metric_name]

        if start_time:
            filtered_metrics = [m for m in filtered_metrics if m.timestamp >= start_time]

        if end_time:
            filtered_metrics = [m for m in filtered_metrics if m.timestamp <= end_time]

        return filtered_metrics

    async def save_metrics(self):
        """Save metrics to persistent storage."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        metrics_file = self.storage_path / f"metrics_{timestamp}.json"

        data = {
            'metrics': [metric.to_dict() for metric in self.metrics],
            'saved_at': datetime.now(timezone.utc).isoformat()
        }

        async with aiofiles.open(metrics_file, 'w') as f:
            await f.write(json.dumps(data, indent=2, default=str))

    async def load_metrics(self, file_pattern: str = "metrics_*.json"):
        """Load metrics from storage."""
        self.metrics = []

        for metrics_file in self.storage_path.glob(file_pattern):
            try:
                async with aiofiles.open(metrics_file, 'r') as f:
                    content = await f.read()
                    data = json.loads(content)

                for metric_data in data.get('metrics', []):
                    metric = TestMetric(
                        name=metric_data['name'],
                        metric_type=MetricType(metric_data['metric_type']),
                        value=metric_data['value'],
                        timestamp=datetime.fromisoformat(metric_data['timestamp']),
                        labels=metric_data.get('labels', {}),
                        description=metric_data.get('description', ''),
                        unit=metric_data.get('unit', '')
                    )
                    self.metrics.append(metric)

            except Exception as e:
                logging.error(f"Failed to load metrics from {metrics_file}: {str(e)}")

    def start_prometheus_server(self, port: int = 8000):
        """Start Prometheus metrics server."""
        start_http_server(port, registry=self.registry)
        logging.info(f"Prometheus metrics server started on port {port}")


class AlertManager:
    """Manages test metric alerts."""

    def __init__(self, storage_path: Path = Path("test_alerts")):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.alert_rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.alert_cooldowns: Dict[str, datetime] = {}
        self.notification_handlers: List[Callable] = []

    def add_alert_rule(self, rule: AlertRule):
        """Add an alert rule."""
        self.alert_rules[rule.rule_id] = rule

    def remove_alert_rule(self, rule_id: str):
        """Remove an alert rule."""
        if rule_id in self.alert_rules:
            del self.alert_rules[rule_id]

    def add_notification_handler(self, handler: Callable[[Alert], None]):
        """Add notification handler for alerts."""
        self.notification_handlers.append(handler)

    async def evaluate_metrics(self, metrics: List[TestMetric]):
        """Evaluate metrics against alert rules."""
        for metric in metrics:
            for rule in self.alert_rules.values():
                if rule.metric_name == metric.name:
                    await self._evaluate_rule(rule, metric)

    async def _evaluate_rule(self, rule: AlertRule, metric: TestMetric):
        """Evaluate a single rule against a metric."""
        # Check cooldown
        cooldown_key = f"{rule.rule_id}_{metric.name}"
        if cooldown_key in self.alert_cooldowns:
            cooldown_end = self.alert_cooldowns[cooldown_key] + timedelta(minutes=rule.cooldown_minutes)
            if datetime.now(timezone.utc) < cooldown_end:
                return

        # Evaluate rule
        if rule.evaluate(metric.value):
            await self._trigger_alert(rule, metric)
        else:
            # Check if we need to resolve an existing alert
            await self._resolve_alert(rule.rule_id, metric.name)

    async def _trigger_alert(self, rule: AlertRule, metric: TestMetric):
        """Trigger an alert."""
        import uuid

        alert_id = str(uuid.uuid4())
        alert = Alert(
            alert_id=alert_id,
            metric_name=metric.name,
            severity=rule.severity,
            message=rule.format_message(metric.value),
            threshold_value=rule.threshold,
            actual_value=metric.value,
            triggered_at=datetime.now(timezone.utc),
            metadata={'rule_id': rule.rule_id, 'metric_timestamp': metric.timestamp.isoformat()}
        )

        self.active_alerts[alert_id] = alert
        self.alert_history.append(alert)

        # Set cooldown
        cooldown_key = f"{rule.rule_id}_{metric.name}"
        self.alert_cooldowns[cooldown_key] = datetime.now(timezone.utc)

        # Send notifications
        await self._send_notifications(alert)

        logging.warning(f"Alert triggered: {alert.message}")

    async def _resolve_alert(self, rule_id: str, metric_name: str):
        """Resolve alerts for a specific rule and metric."""
        alerts_to_resolve = [
            alert for alert in self.active_alerts.values()
            if (alert.metadata.get('rule_id') == rule_id and
                alert.metric_name == metric_name and
                alert.is_active)
        ]

        for alert in alerts_to_resolve:
            alert.resolved_at = datetime.now(timezone.utc)
            del self.active_alerts[alert.alert_id]
            logging.info(f"Alert resolved: {alert.alert_id}")

    async def _send_notifications(self, alert: Alert):
        """Send alert notifications."""
        for handler in self.notification_handlers:
            try:
                await handler(alert) if asyncio.iscoroutinefunction(handler) else handler(alert)
            except Exception as e:
                logging.error(f"Failed to send notification: {str(e)}")

    def get_active_alerts(self, severity: AlertSeverity = None) -> List[Alert]:
        """Get active alerts, optionally filtered by severity."""
        alerts = list(self.active_alerts.values())
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        return alerts

    async def save_alerts(self):
        """Save alerts to persistent storage."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        alerts_file = self.storage_path / f"alerts_{timestamp}.json"

        data = {
            'active_alerts': [alert.to_dict() for alert in self.active_alerts.values()],
            'alert_history': [alert.to_dict() for alert in self.alert_history],
            'alert_rules': [asdict(rule) for rule in self.alert_rules.values()],
            'saved_at': datetime.now(timezone.utc).isoformat()
        }

        async with aiofiles.open(alerts_file, 'w') as f:
            await f.write(json.dumps(data, indent=2, default=str))


class TrendAnalyzer:
    """Analyzes trends in test metrics."""

    def __init__(self, min_data_points: int = 10):
        self.min_data_points = min_data_points

    def analyze_trend(self, metrics: List[TestMetric], period_days: int = 7) -> Optional[TrendAnalysis]:
        """Analyze trend for a metric over a period."""
        if len(metrics) < self.min_data_points:
            return None

        # Sort metrics by timestamp
        sorted_metrics = sorted(metrics, key=lambda m: m.timestamp)

        # Filter to period
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=period_days)
        period_metrics = [m for m in sorted_metrics if start_time <= m.timestamp <= end_time]

        if len(period_metrics) < self.min_data_points:
            return None

        # Convert to numerical data
        timestamps = [m.timestamp.timestamp() for m in period_metrics]
        values = [m.value for m in period_metrics]

        # Calculate linear regression
        slope, confidence = self._calculate_linear_regression(timestamps, values)

        # Determine trend direction
        direction = self._determine_trend_direction(slope, confidence)

        # Calculate percentage change
        start_value = period_metrics[0].value
        end_value = period_metrics[-1].value
        percentage_change = ((end_value - start_value) / start_value * 100) if start_value != 0 else 0

        return TrendAnalysis(
            metric_name=metrics[0].name,
            direction=direction,
            slope=slope,
            confidence=confidence,
            period_days=period_days,
            data_points=len(period_metrics),
            start_value=start_value,
            end_value=end_value,
            percentage_change=percentage_change,
            analysis_timestamp=datetime.now(timezone.utc)
        )

    def _calculate_linear_regression(self, x: List[float], y: List[float]) -> Tuple[float, float]:
        """Calculate linear regression slope and R-squared confidence."""
        if len(x) != len(y) or len(x) < 2:
            return 0.0, 0.0

        n = len(x)
        x_mean = statistics.mean(x)
        y_mean = statistics.mean(y)

        # Calculate slope
        numerator = sum((x[i] - x_mean) * (y[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return 0.0, 0.0

        slope = numerator / denominator

        # Calculate R-squared (confidence)
        y_pred = [slope * (x[i] - x_mean) + y_mean for i in range(n)]
        ss_res = sum((y[i] - y_pred[i]) ** 2 for i in range(n))
        ss_tot = sum((y[i] - y_mean) ** 2 for i in range(n))

        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0.0

        return slope, max(0.0, min(1.0, r_squared))

    def _determine_trend_direction(self, slope: float, confidence: float) -> TrendDirection:
        """Determine trend direction based on slope and confidence."""
        if confidence < 0.5:  # Low confidence
            return TrendDirection.UNKNOWN

        threshold = 0.001  # Minimum slope to consider significant

        if abs(slope) < threshold:
            return TrendDirection.STABLE
        elif slope > threshold:
            return TrendDirection.IMPROVING
        else:
            return TrendDirection.DEGRADING

    def analyze_multiple_metrics(self, metrics_groups: Dict[str, List[TestMetric]],
                                period_days: int = 7) -> Dict[str, TrendAnalysis]:
        """Analyze trends for multiple metrics."""
        analyses = {}

        for metric_name, metrics in metrics_groups.items():
            analysis = self.analyze_trend(metrics, period_days)
            if analysis:
                analyses[metric_name] = analysis

        return analyses


class TestHealthMonitor:
    """Comprehensive test health monitoring system."""

    def __init__(self, storage_path: Path = Path("test_health")):
        self.storage_path = storage_path
        self.storage_path.mkdir(parents=True, exist_ok=True)

        self.metrics_collector = MetricsCollector(storage_path / "metrics")
        self.alert_manager = AlertManager(storage_path / "alerts")
        self.trend_analyzer = TrendAnalyzer()

        self.health_checks: List[Callable] = []
        self.monitoring_active = False

        # Setup default alert rules
        self._setup_default_alert_rules()

        # Setup default notification handlers
        self._setup_default_notifications()

    def _setup_default_alert_rules(self):
        """Setup default alert rules for common test metrics."""
        default_rules = [
            AlertRule(
                rule_id="test_failure_rate_high",
                metric_name="test_failure_rate",
                condition="greater_than",
                threshold=0.10,  # 10% failure rate
                severity=AlertSeverity.WARNING,
                message_template="High test failure rate: {value:.1%} > {threshold:.1%}",
                cooldown_minutes=30
            ),
            AlertRule(
                rule_id="test_failure_rate_critical",
                metric_name="test_failure_rate",
                condition="greater_than",
                threshold=0.25,  # 25% failure rate
                severity=AlertSeverity.CRITICAL,
                message_template="Critical test failure rate: {value:.1%} > {threshold:.1%}",
                cooldown_minutes=15
            ),
            AlertRule(
                rule_id="test_duration_slow",
                metric_name="test_duration_avg",
                condition="greater_than",
                threshold=300.0,  # 5 minutes
                severity=AlertSeverity.WARNING,
                message_template="Slow test execution: {value:.1f}s > {threshold:.1f}s",
                cooldown_minutes=60
            ),
            AlertRule(
                rule_id="coverage_drop",
                metric_name="code_coverage",
                condition="less_than",
                threshold=0.80,  # 80% coverage
                severity=AlertSeverity.WARNING,
                message_template="Code coverage dropped: {value:.1%} < {threshold:.1%}",
                cooldown_minutes=120
            )
        ]

        for rule in default_rules:
            self.alert_manager.add_alert_rule(rule)

    def _setup_default_notifications(self):
        """Setup default notification handlers."""
        async def log_notification(alert: Alert):
            logging.warning(f"TEST ALERT [{alert.severity.value.upper()}]: {alert.message}")

        self.alert_manager.add_notification_handler(log_notification)

    def add_health_check(self, check_func: Callable[[], TestMetric]):
        """Add a health check function."""
        self.health_checks.append(check_func)

    def record_test_result(self, test_name: str, passed: bool, duration: float,
                          coverage: Optional[float] = None, labels: Dict[str, str] = None):
        """Record test execution result."""
        timestamp = datetime.now(timezone.utc)
        base_labels = labels or {}
        base_labels.update({'test_name': test_name})

        # Record test execution
        self.metrics_collector.record_metric(TestMetric(
            name="test_executed",
            metric_type=MetricType.COUNTER,
            value=1.0,
            timestamp=timestamp,
            labels=base_labels,
            description="Number of tests executed"
        ))

        # Record test result
        self.metrics_collector.record_metric(TestMetric(
            name="test_passed" if passed else "test_failed",
            metric_type=MetricType.COUNTER,
            value=1.0,
            timestamp=timestamp,
            labels=base_labels,
            description=f"Number of tests {'passed' if passed else 'failed'}"
        ))

        # Record test duration
        self.metrics_collector.record_metric(TestMetric(
            name="test_duration",
            metric_type=MetricType.HISTOGRAM,
            value=duration,
            timestamp=timestamp,
            labels=base_labels,
            description="Test execution duration",
            unit="seconds"
        ))

        # Record coverage if provided
        if coverage is not None:
            self.metrics_collector.record_metric(TestMetric(
                name="code_coverage",
                metric_type=MetricType.GAUGE,
                value=coverage,
                timestamp=timestamp,
                labels=base_labels,
                description="Code coverage percentage",
                unit="percentage"
            ))

    async def start_monitoring(self, interval_seconds: int = 60):
        """Start continuous monitoring."""
        self.monitoring_active = True

        while self.monitoring_active:
            try:
                # Run health checks
                await self._run_health_checks()

                # Calculate aggregate metrics
                await self._calculate_aggregate_metrics()

                # Evaluate alerts
                recent_metrics = self.metrics_collector.get_metrics(
                    start_time=datetime.now(timezone.utc) - timedelta(minutes=5)
                )
                await self.alert_manager.evaluate_metrics(recent_metrics)

                # Save data periodically
                await self._periodic_save()

                await asyncio.sleep(interval_seconds)

            except Exception as e:
                logging.error(f"Error in monitoring loop: {str(e)}")
                await asyncio.sleep(interval_seconds)

    def stop_monitoring(self):
        """Stop continuous monitoring."""
        self.monitoring_active = False

    async def _run_health_checks(self):
        """Run all registered health checks."""
        for check_func in self.health_checks:
            try:
                if asyncio.iscoroutinefunction(check_func):
                    metric = await check_func()
                else:
                    metric = check_func()

                if isinstance(metric, TestMetric):
                    self.metrics_collector.record_metric(metric)

            except Exception as e:
                logging.error(f"Health check failed: {str(e)}")

    async def _calculate_aggregate_metrics(self):
        """Calculate aggregate metrics from collected data."""
        now = datetime.now(timezone.utc)
        last_hour = now - timedelta(hours=1)

        # Get recent test metrics
        recent_metrics = self.metrics_collector.get_metrics(start_time=last_hour)

        if not recent_metrics:
            return

        # Group metrics by name
        metrics_by_name = {}
        for metric in recent_metrics:
            if metric.name not in metrics_by_name:
                metrics_by_name[metric.name] = []
            metrics_by_name[metric.name].append(metric)

        # Calculate failure rate
        passed_tests = len([m for m in recent_metrics if m.name == "test_passed"])
        failed_tests = len([m for m in recent_metrics if m.name == "test_failed"])
        total_tests = passed_tests + failed_tests

        if total_tests > 0:
            failure_rate = failed_tests / total_tests
            self.metrics_collector.record_metric(TestMetric(
                name="test_failure_rate",
                metric_type=MetricType.GAUGE,
                value=failure_rate,
                timestamp=now,
                description="Test failure rate over last hour"
            ))

        # Calculate average test duration
        duration_metrics = [m for m in recent_metrics if m.name == "test_duration"]
        if duration_metrics:
            avg_duration = statistics.mean(m.value for m in duration_metrics)
            self.metrics_collector.record_metric(TestMetric(
                name="test_duration_avg",
                metric_type=MetricType.GAUGE,
                value=avg_duration,
                timestamp=now,
                description="Average test duration over last hour",
                unit="seconds"
            ))

    async def _periodic_save(self):
        """Periodically save metrics and alerts."""
        # Save every hour
        if datetime.now().minute == 0:
            await self.metrics_collector.save_metrics()
            await self.alert_manager.save_alerts()

    def generate_health_report(self, period_days: int = 7) -> Dict[str, Any]:
        """Generate comprehensive health report."""
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=period_days)

        # Get metrics for period
        period_metrics = self.metrics_collector.get_metrics(start_time=start_time, end_time=end_time)

        # Group metrics by name
        metrics_by_name = {}
        for metric in period_metrics:
            if metric.name not in metrics_by_name:
                metrics_by_name[metric.name] = []
            metrics_by_name[metric.name].append(metric)

        # Analyze trends
        trend_analyses = self.trend_analyzer.analyze_multiple_metrics(metrics_by_name, period_days)

        # Calculate summary statistics
        summary = {
            'period': {
                'start': start_time.isoformat(),
                'end': end_time.isoformat(),
                'days': period_days
            },
            'metrics_summary': {},
            'trends': {name: analysis.to_dict() for name, analysis in trend_analyses.items()},
            'alerts': {
                'active_alerts': len(self.alert_manager.get_active_alerts()),
                'critical_alerts': len(self.alert_manager.get_active_alerts(AlertSeverity.CRITICAL)),
                'warning_alerts': len(self.alert_manager.get_active_alerts(AlertSeverity.WARNING)),
                'total_alerts_triggered': len([a for a in self.alert_manager.alert_history
                                             if a.triggered_at >= start_time])
            },
            'health_score': self._calculate_health_score(trend_analyses)
        }

        # Calculate metrics summary
        for metric_name, metrics in metrics_by_name.items():
            if metrics:
                values = [m.value for m in metrics]
                summary['metrics_summary'][metric_name] = {
                    'count': len(values),
                    'avg': statistics.mean(values),
                    'min': min(values),
                    'max': max(values),
                    'std': statistics.stdev(values) if len(values) > 1 else 0
                }

        return summary

    def _calculate_health_score(self, trend_analyses: Dict[str, TrendAnalysis]) -> float:
        """Calculate overall health score (0-100)."""
        if not trend_analyses:
            return 50.0  # Neutral score

        scores = []

        for analysis in trend_analyses.values():
            # Score based on trend direction and confidence
            if analysis.direction == TrendDirection.IMPROVING:
                score = 75 + (analysis.confidence * 25)
            elif analysis.direction == TrendDirection.STABLE:
                score = 60 + (analysis.confidence * 20)
            elif analysis.direction == TrendDirection.DEGRADING:
                score = 25 - (analysis.confidence * 25)
            else:  # UNKNOWN
                score = 50

            # Weight by confidence
            weighted_score = score * analysis.confidence + 50 * (1 - analysis.confidence)
            scores.append(max(0, min(100, weighted_score)))

        return statistics.mean(scores) if scores else 50.0


# Factory function for creating monitoring system
def create_test_monitor(storage_path: str = "test_health") -> TestHealthMonitor:
    """Create test health monitoring system with default configuration."""
    return TestHealthMonitor(Path(storage_path))


# Notification handlers
async def slack_notification_handler(webhook_url: str):
    """Create Slack notification handler."""
    async def handler(alert: Alert):
        color = {
            AlertSeverity.INFO: "good",
            AlertSeverity.WARNING: "warning",
            AlertSeverity.ERROR: "danger",
            AlertSeverity.CRITICAL: "danger"
        }.get(alert.severity, "warning")

        payload = {
            "attachments": [{
                "color": color,
                "title": f"Test Alert: {alert.severity.value.upper()}",
                "text": alert.message,
                "fields": [
                    {"title": "Metric", "value": alert.metric_name, "short": True},
                    {"title": "Threshold", "value": str(alert.threshold_value), "short": True},
                    {"title": "Actual", "value": str(alert.actual_value), "short": True},
                    {"title": "Time", "value": alert.triggered_at.strftime("%Y-%m-%d %H:%M:%S"), "short": True}
                ]
            }]
        }

        async with aiohttp.ClientSession() as session:
            await session.post(webhook_url, json=payload)

    return handler


async def email_notification_handler(smtp_config: Dict[str, Any]):
    """Create email notification handler."""
    async def handler(alert: Alert):
        # This would integrate with an SMTP library
        logging.info(f"Email notification would be sent for alert: {alert.alert_id}")

    return handler