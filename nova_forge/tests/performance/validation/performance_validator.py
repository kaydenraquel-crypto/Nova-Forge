"""
Advanced Performance Validation Framework for Nova Forge Phase 3.

This module provides comprehensive performance validation capabilities including
threshold management, regression detection, SLA monitoring, and automated
performance analysis with trend detection and alerting.
"""

import asyncio
import json
import logging
import statistics
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np
from scipy import stats

from pydantic import BaseModel


class PerformanceMetric(Enum):
    """Types of performance metrics."""
    RESPONSE_TIME = "response_time"
    THROUGHPUT = "throughput"
    ERROR_RATE = "error_rate"
    CPU_USAGE = "cpu_usage"
    MEMORY_USAGE = "memory_usage"
    DISK_IO = "disk_io"
    NETWORK_IO = "network_io"
    CONCURRENT_USERS = "concurrent_users"
    SUCCESS_RATE = "success_rate"
    LATENCY_P50 = "latency_p50"
    LATENCY_P95 = "latency_p95"
    LATENCY_P99 = "latency_p99"


class ThresholdOperator(Enum):
    """Threshold comparison operators."""
    LESS_THAN = "lt"
    LESS_THAN_OR_EQUAL = "lte"
    GREATER_THAN = "gt"
    GREATER_THAN_OR_EQUAL = "gte"
    EQUAL = "eq"
    NOT_EQUAL = "ne"
    BETWEEN = "between"
    OUTSIDE = "outside"


class ValidationSeverity(Enum):
    """Validation result severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    BLOCKER = "blocker"


@dataclass
class PerformanceThreshold:
    """Performance threshold definition."""
    metric: PerformanceMetric
    operator: ThresholdOperator
    value: Union[float, List[float]]
    warning_value: Optional[Union[float, List[float]]] = None
    description: str = ""
    enabled: bool = True
    tags: Set[str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = set()


@dataclass
class ValidationResult:
    """Result of a performance validation."""
    metric: PerformanceMetric
    threshold: PerformanceThreshold
    actual_value: float
    expected_value: Union[float, List[float]]
    passed: bool
    severity: ValidationSeverity
    message: str
    timestamp: datetime = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'metric': self.metric.value,
            'threshold': asdict(self.threshold),
            'severity': self.severity.value,
            'timestamp': self.timestamp.isoformat(),
            'tags': list(self.threshold.tags)
        }


@dataclass
class SLA:
    """Service Level Agreement definition."""
    name: str
    description: str
    thresholds: List[PerformanceThreshold]
    measurement_window: timedelta = timedelta(hours=1)
    evaluation_frequency: timedelta = timedelta(minutes=5)
    consecutive_violations_limit: int = 3
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'name': self.name,
            'description': self.description,
            'thresholds': [asdict(threshold) for threshold in self.thresholds],
            'measurement_window': self.measurement_window.total_seconds(),
            'evaluation_frequency': self.evaluation_frequency.total_seconds(),
            'consecutive_violations_limit': self.consecutive_violations_limit,
            'enabled': self.enabled
        }


@dataclass
class PerformanceBaseline:
    """Performance baseline for comparison."""
    name: str
    metrics: Dict[PerformanceMetric, Dict[str, float]]
    created_at: datetime
    confidence_level: float = 0.95
    sample_size: int = 0
    environment: str = "production"
    version: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'name': self.name,
            'metrics': {metric.value: values for metric, values in self.metrics.items()},
            'created_at': self.created_at.isoformat(),
            'confidence_level': self.confidence_level,
            'sample_size': self.sample_size,
            'environment': self.environment,
            'version': self.version
        }


class PerformanceValidator:
    """
    Advanced performance validation framework.

    Provides comprehensive performance validation including threshold checking,
    regression detection, SLA monitoring, and automated analysis with alerting.
    """

    def __init__(self, work_dir: Path = Path("performance_validation")):
        """
        Initialize performance validator.

        Args:
            work_dir: Working directory for validation artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Configuration storage
        self.thresholds: Dict[str, List[PerformanceThreshold]] = {}
        self.slas: Dict[str, SLA] = {}
        self.baselines: Dict[str, PerformanceBaseline] = {}

        # Results storage
        self.validation_history: List[ValidationResult] = []
        self.sla_violations: List[Dict[str, Any]] = []

        # Alert callbacks
        self.alert_callbacks: List[Callable[[ValidationResult], None]] = []

        # Setup logging
        self._setup_logging()

        # Load configuration
        self._load_configuration()

    def _setup_logging(self):
        """Setup validation logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"performance_validator.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "performance_validation.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _load_configuration(self):
        """Load validation configuration."""
        # Load thresholds
        thresholds_file = self.work_dir / "thresholds.json"
        if thresholds_file.exists():
            try:
                with open(thresholds_file, 'r') as f:
                    thresholds_data = json.load(f)

                for test_name, threshold_list in thresholds_data.items():
                    self.thresholds[test_name] = [
                        PerformanceThreshold(
                            metric=PerformanceMetric(t['metric']),
                            operator=ThresholdOperator(t['operator']),
                            value=t['value'],
                            warning_value=t.get('warning_value'),
                            description=t.get('description', ''),
                            enabled=t.get('enabled', True),
                            tags=set(t.get('tags', []))
                        )
                        for t in threshold_list
                    ]

                self.logger.info(f"Loaded thresholds for {len(self.thresholds)} tests")

            except Exception as e:
                self.logger.error(f"Failed to load thresholds: {str(e)}")

        # Load SLAs
        slas_file = self.work_dir / "slas.json"
        if slas_file.exists():
            try:
                with open(slas_file, 'r') as f:
                    slas_data = json.load(f)

                for sla_name, sla_config in slas_data.items():
                    thresholds = [
                        PerformanceThreshold(
                            metric=PerformanceMetric(t['metric']),
                            operator=ThresholdOperator(t['operator']),
                            value=t['value'],
                            warning_value=t.get('warning_value'),
                            description=t.get('description', ''),
                            enabled=t.get('enabled', True),
                            tags=set(t.get('tags', []))
                        )
                        for t in sla_config['thresholds']
                    ]

                    self.slas[sla_name] = SLA(
                        name=sla_name,
                        description=sla_config['description'],
                        thresholds=thresholds,
                        measurement_window=timedelta(seconds=sla_config.get('measurement_window', 3600)),
                        evaluation_frequency=timedelta(seconds=sla_config.get('evaluation_frequency', 300)),
                        consecutive_violations_limit=sla_config.get('consecutive_violations_limit', 3),
                        enabled=sla_config.get('enabled', True)
                    )

                self.logger.info(f"Loaded {len(self.slas)} SLAs")

            except Exception as e:
                self.logger.error(f"Failed to load SLAs: {str(e)}")

        # Load baselines
        baselines_file = self.work_dir / "baselines.json"
        if baselines_file.exists():
            try:
                with open(baselines_file, 'r') as f:
                    baselines_data = json.load(f)

                for baseline_name, baseline_config in baselines_data.items():
                    metrics = {}
                    for metric_name, metric_data in baseline_config['metrics'].items():
                        metrics[PerformanceMetric(metric_name)] = metric_data

                    self.baselines[baseline_name] = PerformanceBaseline(
                        name=baseline_name,
                        metrics=metrics,
                        created_at=datetime.fromisoformat(baseline_config['created_at']),
                        confidence_level=baseline_config.get('confidence_level', 0.95),
                        sample_size=baseline_config.get('sample_size', 0),
                        environment=baseline_config.get('environment', 'production'),
                        version=baseline_config.get('version', '')
                    )

                self.logger.info(f"Loaded {len(self.baselines)} performance baselines")

            except Exception as e:
                self.logger.error(f"Failed to load baselines: {str(e)}")

    def add_threshold(self, test_name: str, threshold: PerformanceThreshold):
        """
        Add a performance threshold for a test.

        Args:
            test_name: Name of the test
            threshold: Threshold definition
        """
        if test_name not in self.thresholds:
            self.thresholds[test_name] = []

        self.thresholds[test_name].append(threshold)
        self.logger.info(f"Added threshold for {test_name}: {threshold.metric.value}")

    def add_sla(self, sla: SLA):
        """
        Add a Service Level Agreement.

        Args:
            sla: SLA definition
        """
        self.slas[sla.name] = sla
        self.logger.info(f"Added SLA: {sla.name}")

    def add_baseline(self, baseline: PerformanceBaseline):
        """
        Add a performance baseline.

        Args:
            baseline: Baseline definition
        """
        self.baselines[baseline.name] = baseline
        self.logger.info(f"Added baseline: {baseline.name}")

    def add_alert_callback(self, callback: Callable[[ValidationResult], None]):
        """
        Add alert callback for validation results.

        Args:
            callback: Callback function
        """
        self.alert_callbacks.append(callback)

    async def validate_performance_metrics(self, test_name: str,
                                         metrics: Dict[PerformanceMetric, float]) -> List[ValidationResult]:
        """
        Validate performance metrics against thresholds.

        Args:
            test_name: Name of the test
            metrics: Performance metrics to validate

        Returns:
            List of validation results
        """
        self.logger.info(f"Validating performance metrics for {test_name}")

        results = []

        # Get thresholds for this test
        test_thresholds = self.thresholds.get(test_name, [])

        for threshold in test_thresholds:
            if not threshold.enabled:
                continue

            metric_value = metrics.get(threshold.metric)

            if metric_value is None:
                result = ValidationResult(
                    metric=threshold.metric,
                    threshold=threshold,
                    actual_value=0,
                    expected_value=threshold.value,
                    passed=False,
                    severity=ValidationSeverity.WARNING,
                    message=f"Metric {threshold.metric.value} not found in results"
                )
                results.append(result)
                continue

            # Evaluate threshold
            passed, severity, message = self._evaluate_threshold(threshold, metric_value)

            result = ValidationResult(
                metric=threshold.metric,
                threshold=threshold,
                actual_value=metric_value,
                expected_value=threshold.value,
                passed=passed,
                severity=severity,
                message=message
            )

            results.append(result)

            # Store in history
            self.validation_history.append(result)

            # Trigger alerts if needed
            if not passed and severity in [ValidationSeverity.CRITICAL, ValidationSeverity.BLOCKER]:
                await self._trigger_alerts(result)

        self.logger.info(f"Validation completed: {len(results)} checks performed")

        return results

    def _evaluate_threshold(self, threshold: PerformanceThreshold,
                          actual_value: float) -> tuple[bool, ValidationSeverity, str]:
        """Evaluate a single threshold."""
        operator = threshold.operator
        expected = threshold.value
        warning_value = threshold.warning_value

        # Check warning threshold first
        if warning_value is not None:
            warning_violated = self._check_threshold_condition(operator, actual_value, warning_value)
            if warning_violated:
                return False, ValidationSeverity.WARNING, self._format_threshold_message(
                    threshold, actual_value, "warning threshold exceeded"
                )

        # Check main threshold
        violated = self._check_threshold_condition(operator, actual_value, expected)

        if violated:
            severity = ValidationSeverity.CRITICAL
            if "blocker" in threshold.tags:
                severity = ValidationSeverity.BLOCKER

            return False, severity, self._format_threshold_message(
                threshold, actual_value, "threshold violated"
            )

        return True, ValidationSeverity.INFO, self._format_threshold_message(
            threshold, actual_value, "threshold met"
        )

    def _check_threshold_condition(self, operator: ThresholdOperator,
                                 actual: float, expected: Union[float, List[float]]) -> bool:
        """Check if threshold condition is violated."""
        if operator == ThresholdOperator.LESS_THAN:
            return actual >= expected
        elif operator == ThresholdOperator.LESS_THAN_OR_EQUAL:
            return actual > expected
        elif operator == ThresholdOperator.GREATER_THAN:
            return actual <= expected
        elif operator == ThresholdOperator.GREATER_THAN_OR_EQUAL:
            return actual < expected
        elif operator == ThresholdOperator.EQUAL:
            return actual != expected
        elif operator == ThresholdOperator.NOT_EQUAL:
            return actual == expected
        elif operator == ThresholdOperator.BETWEEN:
            if isinstance(expected, list) and len(expected) == 2:
                return not (expected[0] <= actual <= expected[1])
            return False
        elif operator == ThresholdOperator.OUTSIDE:
            if isinstance(expected, list) and len(expected) == 2:
                return expected[0] <= actual <= expected[1]
            return False

        return False

    def _format_threshold_message(self, threshold: PerformanceThreshold,
                                actual_value: float, status: str) -> str:
        """Format threshold validation message."""
        return (f"{threshold.metric.value} {status}: "
                f"actual={actual_value:.2f}, "
                f"expected {threshold.operator.value} {threshold.value}")

    async def _trigger_alerts(self, result: ValidationResult):
        """Trigger alerts for critical validation failures."""
        self.logger.warning(f"Triggering alert for {result.metric.value}: {result.message}")

        for callback in self.alert_callbacks:
            try:
                callback(result)
            except Exception as e:
                self.logger.error(f"Alert callback failed: {str(e)}")

    async def detect_performance_regression(self, test_name: str,
                                          current_metrics: Dict[PerformanceMetric, float],
                                          baseline_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Detect performance regression against baseline.

        Args:
            test_name: Name of the test
            current_metrics: Current performance metrics
            baseline_name: Baseline to compare against (defaults to test_name)

        Returns:
            Regression analysis results
        """
        baseline_name = baseline_name or test_name
        baseline = self.baselines.get(baseline_name)

        if not baseline:
            return {
                'error': f'No baseline found for {baseline_name}',
                'test_name': test_name,
                'baseline_name': baseline_name
            }

        self.logger.info(f"Detecting regression for {test_name} against baseline {baseline_name}")

        regressions = {}
        significant_changes = {}

        for metric, current_value in current_metrics.items():
            baseline_data = baseline.metrics.get(metric)

            if not baseline_data:
                continue

            baseline_mean = baseline_data.get('mean', 0)
            baseline_std = baseline_data.get('std', 0)
            baseline_p95 = baseline_data.get('p95', baseline_mean)

            # Statistical significance test
            if baseline_std > 0:
                z_score = (current_value - baseline_mean) / baseline_std
                p_value = 2 * (1 - stats.norm.cdf(abs(z_score)))

                is_significant = p_value < (1 - baseline.confidence_level)

                if is_significant:
                    significant_changes[metric.value] = {
                        'current_value': current_value,
                        'baseline_mean': baseline_mean,
                        'baseline_std': baseline_std,
                        'z_score': z_score,
                        'p_value': p_value,
                        'change_percent': ((current_value - baseline_mean) / baseline_mean) * 100,
                        'direction': 'improvement' if current_value < baseline_mean else 'regression'
                    }

            # Regression detection based on percentiles
            regression_threshold = baseline_p95 * 1.2  # 20% above P95

            if current_value > regression_threshold:
                regressions[metric.value] = {
                    'current_value': current_value,
                    'baseline_p95': baseline_p95,
                    'threshold': regression_threshold,
                    'severity': 'critical' if current_value > regression_threshold * 1.5 else 'warning'
                }

        return {
            'test_name': test_name,
            'baseline_name': baseline_name,
            'regression_detected': len(regressions) > 0,
            'regressions': regressions,
            'significant_changes': significant_changes,
            'analysis_timestamp': datetime.now(timezone.utc).isoformat()
        }

    async def evaluate_sla_compliance(self, sla_name: str,
                                    metrics_history: List[Dict[PerformanceMetric, float]]) -> Dict[str, Any]:
        """
        Evaluate SLA compliance over time.

        Args:
            sla_name: Name of the SLA to evaluate
            metrics_history: Historical metrics data

        Returns:
            SLA compliance evaluation
        """
        sla = self.slas.get(sla_name)

        if not sla or not sla.enabled:
            return {'error': f'SLA {sla_name} not found or disabled'}

        self.logger.info(f"Evaluating SLA compliance for {sla_name}")

        compliance_results = {
            'sla_name': sla_name,
            'evaluation_timestamp': datetime.now(timezone.utc).isoformat(),
            'measurement_window': sla.measurement_window.total_seconds(),
            'threshold_results': {},
            'overall_compliance': True,
            'violations': [],
            'compliance_percentage': 0.0
        }

        total_checks = 0
        passed_checks = 0

        for threshold in sla.thresholds:
            if not threshold.enabled:
                continue

            threshold_violations = []
            threshold_checks = 0
            threshold_passed = 0

            for metrics in metrics_history:
                metric_value = metrics.get(threshold.metric)

                if metric_value is None:
                    continue

                threshold_checks += 1
                total_checks += 1

                # Check threshold
                violated = self._check_threshold_condition(threshold.operator, metric_value, threshold.value)

                if not violated:
                    threshold_passed += 1
                    passed_checks += 1
                else:
                    violation = {
                        'metric': threshold.metric.value,
                        'actual_value': metric_value,
                        'expected_value': threshold.value,
                        'operator': threshold.operator.value
                    }
                    threshold_violations.append(violation)

            # Calculate threshold compliance
            threshold_compliance = (threshold_passed / threshold_checks) * 100 if threshold_checks > 0 else 100

            compliance_results['threshold_results'][threshold.metric.value] = {
                'compliance_percentage': threshold_compliance,
                'violations_count': len(threshold_violations),
                'total_checks': threshold_checks,
                'violations': threshold_violations
            }

            # Check for consecutive violations
            if len(threshold_violations) >= sla.consecutive_violations_limit:
                compliance_results['overall_compliance'] = False

        # Calculate overall compliance
        compliance_results['compliance_percentage'] = (passed_checks / total_checks) * 100 if total_checks > 0 else 100

        # Log SLA violations if any
        if not compliance_results['overall_compliance']:
            self.sla_violations.append(compliance_results)
            self.logger.warning(f"SLA violation detected for {sla_name}")

        return compliance_results

    async def generate_performance_trends(self, metrics_data: List[Dict[str, Any]],
                                        time_window: timedelta = timedelta(days=7)) -> Dict[str, Any]:
        """
        Generate performance trends analysis.

        Args:
            metrics_data: Historical metrics data with timestamps
            time_window: Time window for trend analysis

        Returns:
            Trends analysis
        """
        self.logger.info("Generating performance trends analysis")

        # Filter data by time window
        cutoff_time = datetime.now(timezone.utc) - time_window
        recent_data = [
            data for data in metrics_data
            if datetime.fromisoformat(data.get('timestamp', '1970-01-01')) >= cutoff_time
        ]

        if len(recent_data) < 2:
            return {'error': 'Insufficient data for trend analysis'}

        trends = {}

        # Analyze each metric
        for metric in PerformanceMetric:
            metric_values = []
            timestamps = []

            for data_point in recent_data:
                if metric.value in data_point:
                    metric_values.append(data_point[metric.value])
                    timestamps.append(datetime.fromisoformat(data_point['timestamp']))

            if len(metric_values) < 2:
                continue

            # Calculate trend
            x = np.array([(t - timestamps[0]).total_seconds() for t in timestamps])
            y = np.array(metric_values)

            # Linear regression
            slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)

            # Trend classification
            if abs(slope) < std_err:
                trend_direction = 'stable'
            elif slope > 0:
                trend_direction = 'increasing'
            else:
                trend_direction = 'decreasing'

            # Calculate percentage change
            if len(metric_values) > 1:
                percent_change = ((metric_values[-1] - metric_values[0]) / metric_values[0]) * 100
            else:
                percent_change = 0

            trends[metric.value] = {
                'direction': trend_direction,
                'slope': slope,
                'r_squared': r_value ** 2,
                'p_value': p_value,
                'percent_change': percent_change,
                'current_value': metric_values[-1],
                'min_value': min(metric_values),
                'max_value': max(metric_values),
                'mean_value': statistics.mean(metric_values),
                'std_dev': statistics.stdev(metric_values) if len(metric_values) > 1 else 0,
                'data_points': len(metric_values)
            }

        return {
            'time_window': time_window.total_seconds(),
            'analysis_timestamp': datetime.now(timezone.utc).isoformat(),
            'data_points_analyzed': len(recent_data),
            'trends': trends
        }

    async def create_baseline_from_metrics(self, baseline_name: str,
                                         metrics_data: List[Dict[PerformanceMetric, float]],
                                         environment: str = "production",
                                         version: str = "") -> PerformanceBaseline:
        """
        Create performance baseline from metrics data.

        Args:
            baseline_name: Name for the baseline
            metrics_data: Historical metrics data
            environment: Environment name
            version: Version identifier

        Returns:
            Created baseline
        """
        self.logger.info(f"Creating baseline {baseline_name} from {len(metrics_data)} data points")

        baseline_metrics = {}

        for metric in PerformanceMetric:
            values = []

            for data_point in metrics_data:
                if metric in data_point:
                    values.append(data_point[metric])

            if values:
                sorted_values = sorted(values)
                baseline_metrics[metric] = {
                    'mean': statistics.mean(values),
                    'median': statistics.median(values),
                    'std': statistics.stdev(values) if len(values) > 1 else 0,
                    'min': min(values),
                    'max': max(values),
                    'p95': sorted_values[int(0.95 * len(sorted_values))],
                    'p99': sorted_values[int(0.99 * len(sorted_values))],
                    'sample_count': len(values)
                }

        baseline = PerformanceBaseline(
            name=baseline_name,
            metrics=baseline_metrics,
            created_at=datetime.now(timezone.utc),
            sample_size=len(metrics_data),
            environment=environment,
            version=version
        )

        self.baselines[baseline_name] = baseline
        await self._save_configuration()

        return baseline

    async def _save_configuration(self):
        """Save configuration to files."""
        # Save thresholds
        thresholds_data = {}
        for test_name, threshold_list in self.thresholds.items():
            thresholds_data[test_name] = [
                {
                    'metric': t.metric.value,
                    'operator': t.operator.value,
                    'value': t.value,
                    'warning_value': t.warning_value,
                    'description': t.description,
                    'enabled': t.enabled,
                    'tags': list(t.tags)
                }
                for t in threshold_list
            ]

        thresholds_file = self.work_dir / "thresholds.json"
        with open(thresholds_file, 'w') as f:
            json.dump(thresholds_data, f, indent=2)

        # Save SLAs
        slas_data = {name: sla.to_dict() for name, sla in self.slas.items()}
        slas_file = self.work_dir / "slas.json"
        with open(slas_file, 'w') as f:
            json.dump(slas_data, f, indent=2, default=str)

        # Save baselines
        baselines_data = {name: baseline.to_dict() for name, baseline in self.baselines.items()}
        baselines_file = self.work_dir / "baselines.json"
        with open(baselines_file, 'w') as f:
            json.dump(baselines_data, f, indent=2, default=str)

    def generate_validation_report(self, start_date: Optional[datetime] = None,
                                 end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Generate comprehensive validation report.

        Args:
            start_date: Start date for report (defaults to 24 hours ago)
            end_date: End date for report (defaults to now)

        Returns:
            Validation report
        """
        if end_date is None:
            end_date = datetime.now(timezone.utc)
        if start_date is None:
            start_date = end_date - timedelta(hours=24)

        # Filter validation history
        filtered_history = [
            result for result in self.validation_history
            if start_date <= result.timestamp <= end_date
        ]

        # Calculate summary statistics
        total_validations = len(filtered_history)
        passed_validations = len([r for r in filtered_history if r.passed])
        failed_validations = total_validations - passed_validations

        severity_counts = {}
        for severity in ValidationSeverity:
            severity_counts[severity.value] = len([r for r in filtered_history if r.severity == severity])

        # Group by metric
        metric_results = {}
        for result in filtered_history:
            metric_name = result.metric.value
            if metric_name not in metric_results:
                metric_results[metric_name] = {'total': 0, 'passed': 0, 'failed': 0}

            metric_results[metric_name]['total'] += 1
            if result.passed:
                metric_results[metric_name]['passed'] += 1
            else:
                metric_results[metric_name]['failed'] += 1

        return {
            'report_period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat()
            },
            'summary': {
                'total_validations': total_validations,
                'passed_validations': passed_validations,
                'failed_validations': failed_validations,
                'success_rate': (passed_validations / total_validations) * 100 if total_validations > 0 else 0,
                'severity_breakdown': severity_counts
            },
            'metric_breakdown': metric_results,
            'recent_failures': [
                result.to_dict() for result in filtered_history[-10:]
                if not result.passed
            ],
            'generated_at': datetime.now(timezone.utc).isoformat()
        }

    async def cleanup(self):
        """Cleanup validator resources."""
        self.logger.info("Cleaning up performance validator")

        # Save final configuration
        await self._save_configuration()

        # Save validation history
        history_file = self.work_dir / "validation_history.json"
        history_data = [result.to_dict() for result in self.validation_history]

        with open(history_file, 'w') as f:
            json.dump(history_data, f, indent=2, default=str)


# Predefined threshold configurations
def create_api_performance_thresholds() -> List[PerformanceThreshold]:
    """Create standard API performance thresholds."""
    return [
        PerformanceThreshold(
            metric=PerformanceMetric.RESPONSE_TIME,
            operator=ThresholdOperator.LESS_THAN,
            value=2000,  # 2 seconds
            warning_value=1000,  # 1 second warning
            description="API response time should be under 2 seconds",
            tags={"api", "performance"}
        ),
        PerformanceThreshold(
            metric=PerformanceMetric.ERROR_RATE,
            operator=ThresholdOperator.LESS_THAN,
            value=0.05,  # 5%
            warning_value=0.02,  # 2% warning
            description="Error rate should be under 5%",
            tags={"api", "reliability"}
        ),
        PerformanceThreshold(
            metric=PerformanceMetric.THROUGHPUT,
            operator=ThresholdOperator.GREATER_THAN,
            value=100,  # 100 RPS
            warning_value=50,  # 50 RPS warning
            description="Throughput should be above 100 RPS",
            tags={"api", "throughput"}
        )
    ]

def create_database_performance_thresholds() -> List[PerformanceThreshold]:
    """Create standard database performance thresholds."""
    return [
        PerformanceThreshold(
            metric=PerformanceMetric.RESPONSE_TIME,
            operator=ThresholdOperator.LESS_THAN,
            value=500,  # 500ms
            warning_value=200,  # 200ms warning
            description="Database query time should be under 500ms",
            tags={"database", "performance"}
        ),
        PerformanceThreshold(
            metric=PerformanceMetric.CPU_USAGE,
            operator=ThresholdOperator.LESS_THAN,
            value=80,  # 80%
            warning_value=60,  # 60% warning
            description="Database CPU usage should be under 80%",
            tags={"database", "resources"}
        )
    ]


# Factory function
def create_performance_validator(work_dir: str = "performance_validation") -> PerformanceValidator:
    """
    Create performance validator.

    Args:
        work_dir: Working directory

    Returns:
        Configured performance validator
    """
    return PerformanceValidator(Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for performance validation."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Performance Validator")
    parser.add_argument("--work-dir", default="performance_validation", help="Working directory")
    parser.add_argument("--test-name", required=True, help="Test name to validate")
    parser.add_argument("--metrics-file", required=True, help="JSON file containing metrics")

    args = parser.parse_args()

    # Create validator
    validator = create_performance_validator(args.work_dir)

    try:
        # Load metrics
        with open(args.metrics_file, 'r') as f:
            metrics_data = json.load(f)

        # Convert to proper format
        metrics = {}
        for metric_name, value in metrics_data.items():
            try:
                metric = PerformanceMetric(metric_name)
                metrics[metric] = float(value)
            except ValueError:
                print(f"Unknown metric: {metric_name}")

        # Validate metrics
        results = await validator.validate_performance_metrics(args.test_name, metrics)

        # Print results
        print(f"\nValidation Results for {args.test_name}:")
        print(f"Total Checks: {len(results)}")

        passed = len([r for r in results if r.passed])
        failed = len(results) - passed

        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        print(f"Success Rate: {(passed/len(results)*100):.1f}%" if results else "N/A")

        for result in results:
            status = "PASS" if result.passed else "FAIL"
            print(f"{result.metric.value}: {status} - {result.message}")

    finally:
        await validator.cleanup()


if __name__ == "__main__":
    asyncio.run(main())