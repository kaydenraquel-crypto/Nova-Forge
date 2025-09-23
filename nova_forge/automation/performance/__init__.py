"""
Performance Regression Detection System for Nova Forge

This package provides comprehensive automated performance regression detection
including baseline management, trend analysis, and alerting capabilities.
"""

from .regression_detector import (
    RegressionDetector,
    PerformanceMetric,
    RegressionFinding,
    RegressionReport,
    RegressionSeverity,
    RegressionType
)

from .baseline_manager import (
    BaselineManager,
    PerformanceBaseline,
    BaselineCalculationMethod,
    BaselineStats
)

from .trend_analyzer import (
    TrendAnalyzer,
    TrendAnalysis,
    TrendDirection,
    TrendStrength
)

from .performance_alerts import (
    PerformanceAlertsManager,
    Alert,
    AlertRule,
    AlertChannel,
    AlertStatus
)

from .metrics import (
    ResponseTimeTracker,
    ThroughputMonitor,
    ResourceTracker,
    track_response_time
)

__version__ = "1.0.0"

__all__ = [
    # Core regression detection
    "RegressionDetector",
    "PerformanceMetric",
    "RegressionFinding",
    "RegressionReport",
    "RegressionSeverity",
    "RegressionType",

    # Baseline management
    "BaselineManager",
    "PerformanceBaseline",
    "BaselineCalculationMethod",
    "BaselineStats",

    # Trend analysis
    "TrendAnalyzer",
    "TrendAnalysis",
    "TrendDirection",
    "TrendStrength",

    # Alerting
    "PerformanceAlertsManager",
    "Alert",
    "AlertRule",
    "AlertChannel",
    "AlertStatus",

    # Metrics tracking
    "ResponseTimeTracker",
    "ThroughputMonitor",
    "ResourceTracker",
    "track_response_time",
]

# Package metadata
__author__ = "Nova Forge Team"
__email__ = "dev@novaforge.com"
__description__ = "Performance regression detection and monitoring for Nova Forge"