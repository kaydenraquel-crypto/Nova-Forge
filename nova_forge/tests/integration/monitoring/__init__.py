"""
Testing metrics monitoring and trend analysis for Nova Forge.

This package provides comprehensive testing metrics collection, monitoring,
alerting, and trend analysis capabilities for continuous quality insights.
"""

from .test_metrics import (
    TestHealthMonitor,
    MetricsCollector,
    AlertManager,
    TrendAnalyzer,
    TestMetric,
    Alert,
    AlertRule,
    TrendAnalysis,
    MetricType,
    AlertSeverity,
    TrendDirection,
    create_test_monitor,
    slack_notification_handler,
    email_notification_handler
)

__version__ = "1.0.0"

__all__ = [
    "TestHealthMonitor",
    "MetricsCollector",
    "AlertManager",
    "TrendAnalyzer",
    "TestMetric",
    "Alert",
    "AlertRule",
    "TrendAnalysis",
    "MetricType",
    "AlertSeverity",
    "TrendDirection",
    "create_test_monitor",
    "slack_notification_handler",
    "email_notification_handler"
]