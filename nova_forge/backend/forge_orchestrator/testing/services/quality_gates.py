"""Quality gates backend with configurable thresholds for Nova Forge."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, UTC
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from ..models import TestExecutionModel, TestResultModel, TestStatus
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.testing.quality_gates")


class QualityGateStatus(str, Enum):
    """Quality gate evaluation status."""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"


class MetricType(str, Enum):
    """Types of quality metrics."""
    TEST_COVERAGE = "test_coverage"
    TEST_SUCCESS_RATE = "test_success_rate"
    PERFORMANCE = "performance"
    SECURITY = "security"
    CODE_QUALITY = "code_quality"
    DUPLICATION = "duplication"
    COMPLEXITY = "complexity"


@dataclass
class QualityThreshold:
    """Configuration for a quality threshold."""

    metric_type: MetricType
    name: str
    description: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    target_value: Optional[float] = None
    warning_threshold: Optional[float] = None
    failure_threshold: Optional[float] = None
    enabled: bool = True
    mandatory: bool = True
    weight: float = 1.0  # Weight for overall quality score


@dataclass
class QualityMetric:
    """A measured quality metric."""

    metric_type: MetricType
    name: str
    value: float
    unit: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QualityGateResult:
    """Result of quality gate evaluation."""

    gate_name: str
    status: QualityGateStatus
    overall_score: float
    passed_checks: int
    failed_checks: int
    warning_checks: int
    skipped_checks: int
    metric_results: List[Dict[str, Any]]
    recommendations: List[str]
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class QualityGateConfig:
    """Configuration for a quality gate."""

    name: str
    description: str
    thresholds: List[QualityThreshold]
    enabled: bool = True
    fail_on_warning: bool = False
    required_metrics: Set[MetricType] = field(default_factory=set)
    tags: List[str] = field(default_factory=list)


class QualityMetricsCollector:
    """Collects quality metrics from various sources."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager

    async def collect_test_metrics(self, execution_id: str) -> List[QualityMetric]:
        """Collect test-related quality metrics."""
        metrics = []

        with self.session_manager.get_session() as session:
            execution = session.query(TestExecutionModel).filter(
                TestExecutionModel.execution_id == execution_id
            ).first()

            if not execution:
                return metrics

            test_results = session.query(TestResultModel).filter(
                TestResultModel.execution_id == execution_id
            ).all()

            # Calculate test success rate
            total_tests = len(test_results)
            if total_tests > 0:
                passed_tests = sum(1 for r in test_results if r.status == TestStatus.PASSED)
                success_rate = passed_tests / total_tests

                metrics.append(QualityMetric(
                    metric_type=MetricType.TEST_SUCCESS_RATE,
                    name="test_success_rate",
                    value=success_rate,
                    unit="percentage",
                    metadata={
                        "total_tests": total_tests,
                        "passed_tests": passed_tests,
                        "execution_id": execution_id,
                    }
                ))

            # Calculate average test duration (performance metric)
            if test_results:
                avg_duration = sum(r.duration_seconds or 0 for r in test_results) / len(test_results)
                metrics.append(QualityMetric(
                    metric_type=MetricType.PERFORMANCE,
                    name="average_test_duration",
                    value=avg_duration,
                    unit="seconds",
                    metadata={"execution_id": execution_id}
                ))

        return metrics

    async def collect_coverage_metrics(self, project_path: str) -> List[QualityMetric]:
        """Collect code coverage metrics."""
        metrics = []

        # Simulate coverage collection (would integrate with coverage.py or similar)
        # In real implementation, this would run coverage analysis
        coverage_data = await self._simulate_coverage_analysis(project_path)

        metrics.append(QualityMetric(
            metric_type=MetricType.TEST_COVERAGE,
            name="line_coverage",
            value=coverage_data["line_coverage"],
            unit="percentage",
            metadata=coverage_data
        ))

        metrics.append(QualityMetric(
            metric_type=MetricType.TEST_COVERAGE,
            name="branch_coverage",
            value=coverage_data["branch_coverage"],
            unit="percentage",
            metadata=coverage_data
        ))

        return metrics

    async def _simulate_coverage_analysis(self, project_path: str) -> Dict[str, Any]:
        """Simulate coverage analysis (placeholder)."""
        # In real implementation, this would run actual coverage tools
        return {
            "line_coverage": 0.85,  # 85%
            "branch_coverage": 0.78,  # 78%
            "function_coverage": 0.92,  # 92%
            "total_lines": 1500,
            "covered_lines": 1275,
            "uncovered_lines": 225,
        }

    async def collect_code_quality_metrics(self, project_path: str) -> List[QualityMetric]:
        """Collect code quality metrics."""
        metrics = []

        # Simulate code quality analysis (would integrate with tools like flake8, pylint, etc.)
        quality_data = await self._simulate_quality_analysis(project_path)

        metrics.append(QualityMetric(
            metric_type=MetricType.CODE_QUALITY,
            name="code_quality_score",
            value=quality_data["overall_score"],
            unit="score",
            metadata=quality_data
        ))

        metrics.append(QualityMetric(
            metric_type=MetricType.COMPLEXITY,
            name="cyclomatic_complexity",
            value=quality_data["avg_complexity"],
            unit="score",
            metadata=quality_data
        ))

        metrics.append(QualityMetric(
            metric_type=MetricType.DUPLICATION,
            name="code_duplication",
            value=quality_data["duplication_rate"],
            unit="percentage",
            metadata=quality_data
        ))

        return metrics

    async def _simulate_quality_analysis(self, project_path: str) -> Dict[str, Any]:
        """Simulate code quality analysis (placeholder)."""
        return {
            "overall_score": 8.2,  # out of 10
            "avg_complexity": 3.4,
            "max_complexity": 12,
            "duplication_rate": 0.08,  # 8%
            "violations": {
                "critical": 2,
                "major": 8,
                "minor": 15,
            },
        }

    async def collect_security_metrics(self, project_path: str) -> List[QualityMetric]:
        """Collect security-related metrics."""
        metrics = []

        # Simulate security analysis (would integrate with tools like bandit, safety, etc.)
        security_data = await self._simulate_security_analysis(project_path)

        metrics.append(QualityMetric(
            metric_type=MetricType.SECURITY,
            name="security_score",
            value=security_data["security_score"],
            unit="score",
            metadata=security_data
        ))

        return metrics

    async def _simulate_security_analysis(self, project_path: str) -> Dict[str, Any]:
        """Simulate security analysis (placeholder)."""
        return {
            "security_score": 0.95,  # 95% secure
            "vulnerabilities": {
                "high": 0,
                "medium": 1,
                "low": 3,
            },
            "dependency_vulnerabilities": 0,
        }


class QualityGateEvaluator:
    """Evaluates quality metrics against configured thresholds."""

    def __init__(self):
        self.default_thresholds = self._load_default_thresholds()

    def _load_default_thresholds(self) -> List[QualityThreshold]:
        """Load default quality thresholds."""
        return [
            QualityThreshold(
                metric_type=MetricType.TEST_SUCCESS_RATE,
                name="test_success_rate",
                description="Percentage of tests that pass",
                min_value=0.8,  # 80% minimum
                warning_threshold=0.85,  # 85% warning
                failure_threshold=0.8,  # 80% failure
                target_value=0.95,  # 95% target
                mandatory=True,
                weight=2.0,
            ),
            QualityThreshold(
                metric_type=MetricType.TEST_COVERAGE,
                name="line_coverage",
                description="Line coverage percentage",
                min_value=0.7,  # 70% minimum
                warning_threshold=0.75,  # 75% warning
                failure_threshold=0.7,  # 70% failure
                target_value=0.9,  # 90% target
                mandatory=True,
                weight=1.5,
            ),
            QualityThreshold(
                metric_type=MetricType.TEST_COVERAGE,
                name="branch_coverage",
                description="Branch coverage percentage",
                min_value=0.6,  # 60% minimum
                warning_threshold=0.65,  # 65% warning
                failure_threshold=0.6,  # 60% failure
                target_value=0.8,  # 80% target
                mandatory=False,
                weight=1.0,
            ),
            QualityThreshold(
                metric_type=MetricType.CODE_QUALITY,
                name="code_quality_score",
                description="Overall code quality score",
                min_value=7.0,  # 7.0 minimum
                warning_threshold=7.5,  # 7.5 warning
                failure_threshold=7.0,  # 7.0 failure
                target_value=9.0,  # 9.0 target
                mandatory=True,
                weight=1.0,
            ),
            QualityThreshold(
                metric_type=MetricType.COMPLEXITY,
                name="cyclomatic_complexity",
                description="Average cyclomatic complexity",
                max_value=5.0,  # 5.0 maximum
                warning_threshold=4.0,  # 4.0 warning
                failure_threshold=5.0,  # 5.0 failure
                target_value=3.0,  # 3.0 target
                mandatory=False,
                weight=0.5,
            ),
            QualityThreshold(
                metric_type=MetricType.SECURITY,
                name="security_score",
                description="Security score",
                min_value=0.9,  # 90% minimum
                warning_threshold=0.95,  # 95% warning
                failure_threshold=0.9,  # 90% failure
                target_value=1.0,  # 100% target
                mandatory=True,
                weight=2.0,
            ),
            QualityThreshold(
                metric_type=MetricType.PERFORMANCE,
                name="average_test_duration",
                description="Average test execution time",
                max_value=5.0,  # 5 seconds maximum
                warning_threshold=3.0,  # 3 seconds warning
                failure_threshold=5.0,  # 5 seconds failure
                target_value=1.0,  # 1 second target
                mandatory=False,
                weight=0.5,
            ),
        ]

    def evaluate_quality_gate(
        self,
        gate_config: QualityGateConfig,
        metrics: List[QualityMetric],
    ) -> QualityGateResult:
        """Evaluate quality gate against metrics."""
        metric_results = []
        passed_checks = 0
        failed_checks = 0
        warning_checks = 0
        skipped_checks = 0
        recommendations = []

        # Create metric lookup
        metric_map = {(m.metric_type, m.name): m for m in metrics}

        # Evaluate each threshold
        for threshold in gate_config.thresholds:
            if not threshold.enabled:
                skipped_checks += 1
                continue

            metric_key = (threshold.metric_type, threshold.name)
            metric = metric_map.get(metric_key)

            if not metric:
                if threshold.mandatory:
                    failed_checks += 1
                    metric_results.append({
                        "threshold": threshold.name,
                        "status": QualityGateStatus.FAILED,
                        "reason": "Metric not available",
                        "mandatory": threshold.mandatory,
                    })
                    recommendations.append(f"Collect missing metric: {threshold.name}")
                else:
                    skipped_checks += 1
                    metric_results.append({
                        "threshold": threshold.name,
                        "status": QualityGateStatus.SKIPPED,
                        "reason": "Optional metric not available",
                        "mandatory": threshold.mandatory,
                    })
                continue

            # Evaluate threshold
            result = self._evaluate_threshold(threshold, metric)
            metric_results.append(result)

            if result["status"] == QualityGateStatus.PASSED:
                passed_checks += 1
            elif result["status"] == QualityGateStatus.FAILED:
                failed_checks += 1
                if result.get("recommendation"):
                    recommendations.append(result["recommendation"])
            elif result["status"] == QualityGateStatus.WARNING:
                warning_checks += 1
                if result.get("recommendation"):
                    recommendations.append(result["recommendation"])

        # Calculate overall status
        overall_status = self._calculate_overall_status(
            gate_config, passed_checks, failed_checks, warning_checks
        )

        # Calculate overall score
        overall_score = self._calculate_overall_score(gate_config.thresholds, metric_results)

        return QualityGateResult(
            gate_name=gate_config.name,
            status=overall_status,
            overall_score=overall_score,
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            warning_checks=warning_checks,
            skipped_checks=skipped_checks,
            metric_results=metric_results,
            recommendations=recommendations,
        )

    def _evaluate_threshold(
        self, threshold: QualityThreshold, metric: QualityMetric
    ) -> Dict[str, Any]:
        """Evaluate a single threshold against a metric."""
        value = metric.value
        status = QualityGateStatus.PASSED
        reason = f"Value {value} meets threshold requirements"
        recommendation = None

        # Check failure conditions
        if threshold.failure_threshold is not None:
            if threshold.min_value is not None and value < threshold.failure_threshold:
                status = QualityGateStatus.FAILED
                reason = f"Value {value} below failure threshold {threshold.failure_threshold}"
                recommendation = f"Improve {threshold.name} to at least {threshold.failure_threshold}"
            elif threshold.max_value is not None and value > threshold.failure_threshold:
                status = QualityGateStatus.FAILED
                reason = f"Value {value} above failure threshold {threshold.failure_threshold}"
                recommendation = f"Reduce {threshold.name} to below {threshold.failure_threshold}"

        # Check warning conditions (if not already failed)
        if status == QualityGateStatus.PASSED and threshold.warning_threshold is not None:
            if threshold.min_value is not None and value < threshold.warning_threshold:
                status = QualityGateStatus.WARNING
                reason = f"Value {value} below warning threshold {threshold.warning_threshold}"
                recommendation = f"Consider improving {threshold.name} to at least {threshold.warning_threshold}"
            elif threshold.max_value is not None and value > threshold.warning_threshold:
                status = QualityGateStatus.WARNING
                reason = f"Value {value} above warning threshold {threshold.warning_threshold}"
                recommendation = f"Consider reducing {threshold.name} to below {threshold.warning_threshold}"

        return {
            "threshold": threshold.name,
            "metric_type": threshold.metric_type,
            "value": value,
            "unit": metric.unit,
            "status": status,
            "reason": reason,
            "recommendation": recommendation,
            "mandatory": threshold.mandatory,
            "weight": threshold.weight,
            "target_value": threshold.target_value,
        }

    def _calculate_overall_status(
        self,
        gate_config: QualityGateConfig,
        passed_checks: int,
        failed_checks: int,
        warning_checks: int,
    ) -> QualityGateStatus:
        """Calculate overall quality gate status."""
        if failed_checks > 0:
            return QualityGateStatus.FAILED

        if warning_checks > 0 and gate_config.fail_on_warning:
            return QualityGateStatus.FAILED

        if warning_checks > 0:
            return QualityGateStatus.WARNING

        return QualityGateStatus.PASSED

    def _calculate_overall_score(
        self, thresholds: List[QualityThreshold], metric_results: List[Dict[str, Any]]
    ) -> float:
        """Calculate weighted overall quality score."""
        total_weight = 0
        weighted_score = 0

        for result in metric_results:
            if result["status"] == QualityGateStatus.SKIPPED:
                continue

            weight = result.get("weight", 1.0)
            total_weight += weight

            # Calculate score based on status
            if result["status"] == QualityGateStatus.PASSED:
                weighted_score += weight * 1.0
            elif result["status"] == QualityGateStatus.WARNING:
                weighted_score += weight * 0.7
            else:  # FAILED
                weighted_score += weight * 0.0

        if total_weight == 0:
            return 0.0

        return weighted_score / total_weight


class QualityGatesService:
    """Main quality gates service."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.collector = QualityMetricsCollector(session_manager)
        self.evaluator = QualityGateEvaluator()
        self.gate_configs: Dict[str, QualityGateConfig] = {}
        self._load_default_gates()

    def _load_default_gates(self) -> None:
        """Load default quality gate configurations."""
        # Default gate for CI/CD pipeline
        self.gate_configs["ci_cd"] = QualityGateConfig(
            name="ci_cd",
            description="Quality gate for CI/CD pipeline",
            thresholds=self.evaluator.default_thresholds,
            fail_on_warning=False,
            required_metrics={
                MetricType.TEST_SUCCESS_RATE,
                MetricType.TEST_COVERAGE,
                MetricType.SECURITY,
            },
            tags=["ci", "cd", "pipeline"],
        )

        # Strict gate for production releases
        strict_thresholds = [t for t in self.evaluator.default_thresholds]
        for threshold in strict_thresholds:
            if threshold.warning_threshold:
                threshold.failure_threshold = threshold.warning_threshold

        self.gate_configs["production"] = QualityGateConfig(
            name="production",
            description="Strict quality gate for production releases",
            thresholds=strict_thresholds,
            fail_on_warning=True,
            required_metrics={
                MetricType.TEST_SUCCESS_RATE,
                MetricType.TEST_COVERAGE,
                MetricType.CODE_QUALITY,
                MetricType.SECURITY,
            },
            tags=["production", "release"],
        )

    async def evaluate_execution(
        self, execution_id: str, gate_name: str = "ci_cd", project_path: str = ""
    ) -> QualityGateResult:
        """Evaluate quality gate for a test execution."""
        gate_config = self.gate_configs.get(gate_name)
        if not gate_config:
            raise ValueError(f"Quality gate '{gate_name}' not found")

        # Collect all relevant metrics
        metrics = []

        # Test metrics
        test_metrics = await self.collector.collect_test_metrics(execution_id)
        metrics.extend(test_metrics)

        # Coverage metrics (if project path provided)
        if project_path:
            coverage_metrics = await self.collector.collect_coverage_metrics(project_path)
            metrics.extend(coverage_metrics)

            code_quality_metrics = await self.collector.collect_code_quality_metrics(project_path)
            metrics.extend(code_quality_metrics)

            security_metrics = await self.collector.collect_security_metrics(project_path)
            metrics.extend(security_metrics)

        # Evaluate quality gate
        return self.evaluator.evaluate_quality_gate(gate_config, metrics)

    async def create_quality_gate(
        self, name: str, description: str, thresholds: List[Dict[str, Any]]
    ) -> QualityGateConfig:
        """Create a new quality gate configuration."""
        threshold_objects = []
        for t in thresholds:
            threshold_objects.append(QualityThreshold(
                metric_type=MetricType(t["metric_type"]),
                name=t["name"],
                description=t["description"],
                min_value=t.get("min_value"),
                max_value=t.get("max_value"),
                target_value=t.get("target_value"),
                warning_threshold=t.get("warning_threshold"),
                failure_threshold=t.get("failure_threshold"),
                enabled=t.get("enabled", True),
                mandatory=t.get("mandatory", True),
                weight=t.get("weight", 1.0),
            ))

        gate_config = QualityGateConfig(
            name=name,
            description=description,
            thresholds=threshold_objects,
        )

        self.gate_configs[name] = gate_config
        return gate_config

    async def update_quality_gate(
        self, name: str, updates: Dict[str, Any]
    ) -> QualityGateConfig:
        """Update an existing quality gate configuration."""
        if name not in self.gate_configs:
            raise ValueError(f"Quality gate '{name}' not found")

        gate_config = self.gate_configs[name]

        # Update basic properties
        if "description" in updates:
            gate_config.description = updates["description"]
        if "enabled" in updates:
            gate_config.enabled = updates["enabled"]
        if "fail_on_warning" in updates:
            gate_config.fail_on_warning = updates["fail_on_warning"]

        # Update thresholds if provided
        if "thresholds" in updates:
            threshold_objects = []
            for t in updates["thresholds"]:
                threshold_objects.append(QualityThreshold(
                    metric_type=MetricType(t["metric_type"]),
                    name=t["name"],
                    description=t["description"],
                    min_value=t.get("min_value"),
                    max_value=t.get("max_value"),
                    target_value=t.get("target_value"),
                    warning_threshold=t.get("warning_threshold"),
                    failure_threshold=t.get("failure_threshold"),
                    enabled=t.get("enabled", True),
                    mandatory=t.get("mandatory", True),
                    weight=t.get("weight", 1.0),
                ))
            gate_config.thresholds = threshold_objects

        return gate_config

    async def list_quality_gates(self) -> List[Dict[str, Any]]:
        """List all quality gate configurations."""
        return [
            {
                "name": name,
                "description": config.description,
                "enabled": config.enabled,
                "threshold_count": len(config.thresholds),
                "required_metrics": list(config.required_metrics),
                "tags": config.tags,
            }
            for name, config in self.gate_configs.items()
        ]

    async def get_quality_gate(self, name: str) -> Optional[QualityGateConfig]:
        """Get a specific quality gate configuration."""
        return self.gate_configs.get(name)