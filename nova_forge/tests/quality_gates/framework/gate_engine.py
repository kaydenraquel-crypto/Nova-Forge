"""
Advanced Quality Gate Engine for Nova Forge Phase 3.

This module provides a comprehensive quality gate framework with configurable
quality thresholds, automated validation, quality metrics calculation,
and sophisticated gate evaluation logic with result aggregation.
"""

import asyncio
import json
import logging
import yaml
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import statistics

from pydantic import BaseModel


class GateType(Enum):
    """Types of quality gates."""
    COVERAGE = "coverage"
    SECURITY = "security"
    PERFORMANCE = "performance"
    RELIABILITY = "reliability"
    MAINTAINABILITY = "maintainability"
    COMPLEXITY = "complexity"
    DUPLICATION = "duplication"
    TESTING = "testing"
    DOCUMENTATION = "documentation"
    COMPLIANCE = "compliance"


class GateStatus(Enum):
    """Quality gate evaluation status."""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"
    ERROR = "error"


class GateAction(Enum):
    """Actions to take based on gate results."""
    ALLOW = "allow"
    BLOCK = "block"
    WARN = "warn"
    REQUIRE_APPROVAL = "require_approval"


class ComparisonOperator(Enum):
    """Comparison operators for gate conditions."""
    GREATER_THAN = "gt"
    GREATER_THAN_OR_EQUAL = "gte"
    LESS_THAN = "lt"
    LESS_THAN_OR_EQUAL = "lte"
    EQUAL = "eq"
    NOT_EQUAL = "ne"
    BETWEEN = "between"
    IN = "in"
    NOT_IN = "not_in"
    MATCHES = "matches"
    CONTAINS = "contains"


@dataclass
class GateCondition:
    """Individual condition within a quality gate."""
    name: str
    metric: str
    operator: ComparisonOperator
    threshold: Union[float, int, str, List[Any]]
    weight: float = 1.0
    description: str = ""
    enabled: bool = True
    warning_threshold: Optional[Union[float, int, str, List[Any]]] = None
    tags: Set[str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = set()


@dataclass
class QualityGate:
    """Quality gate definition."""
    name: str
    gate_type: GateType
    description: str
    conditions: List[GateCondition]
    action_on_failure: GateAction = GateAction.BLOCK
    action_on_warning: GateAction = GateAction.WARN
    required_score: float = 0.8
    enabled: bool = True
    priority: int = 1
    tags: Set[str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = set()


@dataclass
class GateEvaluation:
    """Result of evaluating a single gate condition."""
    condition: GateCondition
    actual_value: Any
    expected_value: Union[float, int, str, List[Any]]
    status: GateStatus
    score: float
    message: str
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            'condition': asdict(self.condition),
            'status': self.status.value,
            'timestamp': self.timestamp.isoformat(),
            'tags': list(self.condition.tags)
        }


@dataclass
class GateResult:
    """Result of evaluating a complete quality gate."""
    gate: QualityGate
    evaluations: List[GateEvaluation]
    overall_status: GateStatus
    overall_score: float
    action_required: GateAction
    summary_message: str
    execution_time_ms: float
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)

    @property
    def passed_conditions(self) -> int:
        """Count of passed conditions."""
        return len([e for e in self.evaluations if e.status == GateStatus.PASSED])

    @property
    def failed_conditions(self) -> int:
        """Count of failed conditions."""
        return len([e for e in self.evaluations if e.status == GateStatus.FAILED])

    @property
    def warning_conditions(self) -> int:
        """Count of warning conditions."""
        return len([e for e in self.evaluations if e.status == GateStatus.WARNING])

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'gate_name': self.gate.name,
            'gate_type': self.gate.gate_type.value,
            'overall_status': self.overall_status.value,
            'overall_score': self.overall_score,
            'action_required': self.action_required.value,
            'summary_message': self.summary_message,
            'execution_time_ms': self.execution_time_ms,
            'timestamp': self.timestamp.isoformat(),
            'conditions_summary': {
                'total': len(self.evaluations),
                'passed': self.passed_conditions,
                'failed': self.failed_conditions,
                'warnings': self.warning_conditions
            },
            'evaluations': [e.to_dict() for e in self.evaluations],
            'gate_config': {
                'name': self.gate.name,
                'description': self.gate.description,
                'required_score': self.gate.required_score,
                'priority': self.gate.priority,
                'tags': list(self.gate.tags)
            }
        }


@dataclass
class PipelineValidation:
    """Result of validating an entire pipeline through quality gates."""
    pipeline_id: str
    gate_results: List[GateResult]
    overall_status: GateStatus
    overall_score: float
    blocking_gates: List[str]
    warning_gates: List[str]
    execution_summary: Dict[str, Any]
    recommendations: List[str]
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'pipeline_id': self.pipeline_id,
            'overall_status': self.overall_status.value,
            'overall_score': self.overall_score,
            'blocking_gates': self.blocking_gates,
            'warning_gates': self.warning_gates,
            'execution_summary': self.execution_summary,
            'recommendations': self.recommendations,
            'timestamp': self.timestamp.isoformat(),
            'gate_results': [result.to_dict() for result in self.gate_results]
        }


class QualityGateEngine:
    """
    Advanced quality gate engine for automated quality validation.

    Provides comprehensive quality gate management with configurable thresholds,
    automated validation, sophisticated scoring, and pipeline integration.
    """

    def __init__(self, config_path: Optional[Path] = None, work_dir: Path = Path("quality_gates")):
        """
        Initialize quality gate engine.

        Args:
            config_path: Path to quality gate configuration file
            work_dir: Working directory for gate artifacts
        """
        self.work_dir = work_dir
        self.work_dir.mkdir(exist_ok=True, parents=True)

        # Gate storage
        self.gates: Dict[str, QualityGate] = {}
        self.gate_sets: Dict[str, List[str]] = {}  # Named sets of gates

        # Results storage
        self.evaluation_history: List[PipelineValidation] = []

        # Callbacks
        self.gate_callbacks: Dict[GateStatus, List[Callable[[GateResult], None]]] = {
            status: [] for status in GateStatus
        }

        # Setup logging
        self._setup_logging()

        # Load configuration
        if config_path:
            self.load_configuration(config_path)
        else:
            self._load_default_gates()

    def _setup_logging(self):
        """Setup gate engine logging."""
        log_dir = self.work_dir / "logs"
        log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger(f"quality_gates.{id(self)}")

        if not self.logger.handlers:
            handler = logging.FileHandler(log_dir / "quality_gates.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def load_configuration(self, config_path: Path):
        """Load quality gate configuration from file."""
        try:
            with open(config_path, 'r') as f:
                if config_path.suffix in ['.yaml', '.yml']:
                    config = yaml.safe_load(f)
                else:
                    config = json.load(f)

            # Load gates
            gates_config = config.get('gates', {})
            for gate_name, gate_config in gates_config.items():
                gate = self._parse_gate_config(gate_name, gate_config)
                self.gates[gate_name] = gate

            # Load gate sets
            self.gate_sets = config.get('gate_sets', {})

            self.logger.info(f"Loaded {len(self.gates)} quality gates from {config_path}")

        except Exception as e:
            self.logger.error(f"Failed to load configuration: {str(e)}")
            self._load_default_gates()

    def _parse_gate_config(self, gate_name: str, config: Dict[str, Any]) -> QualityGate:
        """Parse gate configuration from dictionary."""
        conditions = []

        for condition_config in config.get('conditions', []):
            condition = GateCondition(
                name=condition_config['name'],
                metric=condition_config['metric'],
                operator=ComparisonOperator(condition_config['operator']),
                threshold=condition_config['threshold'],
                weight=condition_config.get('weight', 1.0),
                description=condition_config.get('description', ''),
                enabled=condition_config.get('enabled', True),
                warning_threshold=condition_config.get('warning_threshold'),
                tags=set(condition_config.get('tags', []))
            )
            conditions.append(condition)

        return QualityGate(
            name=gate_name,
            gate_type=GateType(config['type']),
            description=config.get('description', ''),
            conditions=conditions,
            action_on_failure=GateAction(config.get('action_on_failure', 'block')),
            action_on_warning=GateAction(config.get('action_on_warning', 'warn')),
            required_score=config.get('required_score', 0.8),
            enabled=config.get('enabled', True),
            priority=config.get('priority', 1),
            tags=set(config.get('tags', []))
        )

    def _load_default_gates(self):
        """Load default quality gates."""
        self.logger.info("Loading default quality gates")

        # Coverage gate
        coverage_gate = QualityGate(
            name="code_coverage",
            gate_type=GateType.COVERAGE,
            description="Ensure adequate code coverage",
            conditions=[
                GateCondition(
                    name="line_coverage",
                    metric="coverage.line_coverage",
                    operator=ComparisonOperator.GREATER_THAN_OR_EQUAL,
                    threshold=80.0,
                    warning_threshold=70.0,
                    description="Line coverage should be at least 80%"
                ),
                GateCondition(
                    name="branch_coverage",
                    metric="coverage.branch_coverage",
                    operator=ComparisonOperator.GREATER_THAN_OR_EQUAL,
                    threshold=75.0,
                    warning_threshold=65.0,
                    description="Branch coverage should be at least 75%"
                )
            ],
            required_score=0.8
        )

        # Security gate
        security_gate = QualityGate(
            name="security_scan",
            gate_type=GateType.SECURITY,
            description="Security vulnerability assessment",
            conditions=[
                GateCondition(
                    name="critical_vulnerabilities",
                    metric="security.critical_vulnerabilities",
                    operator=ComparisonOperator.EQUAL,
                    threshold=0,
                    description="No critical vulnerabilities allowed"
                ),
                GateCondition(
                    name="high_vulnerabilities",
                    metric="security.high_vulnerabilities",
                    operator=ComparisonOperator.LESS_THAN_OR_EQUAL,
                    threshold=2,
                    warning_threshold=5,
                    description="High vulnerabilities should be minimal"
                )
            ],
            action_on_failure=GateAction.BLOCK
        )

        # Performance gate
        performance_gate = QualityGate(
            name="performance_benchmarks",
            gate_type=GateType.PERFORMANCE,
            description="Performance benchmarks validation",
            conditions=[
                GateCondition(
                    name="response_time",
                    metric="performance.avg_response_time",
                    operator=ComparisonOperator.LESS_THAN_OR_EQUAL,
                    threshold=2000,  # 2 seconds
                    warning_threshold=1500,  # 1.5 seconds
                    description="Average response time should be under 2 seconds"
                ),
                GateCondition(
                    name="error_rate",
                    metric="performance.error_rate",
                    operator=ComparisonOperator.LESS_THAN_OR_EQUAL,
                    threshold=0.05,  # 5%
                    warning_threshold=0.02,  # 2%
                    description="Error rate should be under 5%"
                )
            ]
        )

        # Testing gate
        testing_gate = QualityGate(
            name="test_quality",
            gate_type=GateType.TESTING,
            description="Test quality and execution validation",
            conditions=[
                GateCondition(
                    name="test_success_rate",
                    metric="testing.success_rate",
                    operator=ComparisonOperator.GREATER_THAN_OR_EQUAL,
                    threshold=0.95,  # 95%
                    warning_threshold=0.90,  # 90%
                    description="Test success rate should be at least 95%"
                ),
                GateCondition(
                    name="test_coverage",
                    metric="testing.test_coverage",
                    operator=ComparisonOperator.GREATER_THAN_OR_EQUAL,
                    threshold=80.0,
                    warning_threshold=70.0,
                    description="Test coverage should be at least 80%"
                )
            ]
        )

        # Store default gates
        self.gates = {
            "code_coverage": coverage_gate,
            "security_scan": security_gate,
            "performance_benchmarks": performance_gate,
            "test_quality": testing_gate
        }

        # Define default gate sets
        self.gate_sets = {
            "commit": ["code_coverage", "test_quality"],
            "pull_request": ["code_coverage", "security_scan", "test_quality"],
            "deployment": ["code_coverage", "security_scan", "performance_benchmarks", "test_quality"],
            "production": ["security_scan", "performance_benchmarks"]
        }

    def add_gate(self, gate: QualityGate):
        """Add a quality gate."""
        self.gates[gate.name] = gate
        self.logger.info(f"Added quality gate: {gate.name}")

    def remove_gate(self, gate_name: str):
        """Remove a quality gate."""
        if gate_name in self.gates:
            del self.gates[gate_name]
            self.logger.info(f"Removed quality gate: {gate_name}")

    def add_gate_callback(self, status: GateStatus, callback: Callable[[GateResult], None]):
        """Add callback for gate evaluation results."""
        self.gate_callbacks[status].append(callback)

    async def evaluate_gate(self, gate_name: str, metrics: Dict[str, Any]) -> GateResult:
        """
        Evaluate a single quality gate.

        Args:
            gate_name: Name of the gate to evaluate
            metrics: Metrics data for evaluation

        Returns:
            Gate evaluation result
        """
        gate = self.gates.get(gate_name)
        if not gate:
            raise ValueError(f"Quality gate '{gate_name}' not found")

        if not gate.enabled:
            self.logger.info(f"Skipping disabled gate: {gate_name}")
            return GateResult(
                gate=gate,
                evaluations=[],
                overall_status=GateStatus.SKIPPED,
                overall_score=1.0,
                action_required=GateAction.ALLOW,
                summary_message=f"Gate {gate_name} is disabled",
                execution_time_ms=0
            )

        start_time = datetime.now()
        self.logger.info(f"Evaluating quality gate: {gate_name}")

        evaluations = []
        total_weight = 0
        weighted_score = 0

        for condition in gate.conditions:
            if not condition.enabled:
                continue

            evaluation = await self._evaluate_condition(condition, metrics)
            evaluations.append(evaluation)

            total_weight += condition.weight
            weighted_score += evaluation.score * condition.weight

        # Calculate overall score
        overall_score = weighted_score / total_weight if total_weight > 0 else 0

        # Determine overall status
        failed_evaluations = [e for e in evaluations if e.status == GateStatus.FAILED]
        warning_evaluations = [e for e in evaluations if e.status == GateStatus.WARNING]

        if failed_evaluations:
            overall_status = GateStatus.FAILED
            action_required = gate.action_on_failure
        elif warning_evaluations:
            overall_status = GateStatus.WARNING
            action_required = gate.action_on_warning
        elif overall_score >= gate.required_score:
            overall_status = GateStatus.PASSED
            action_required = GateAction.ALLOW
        else:
            overall_status = GateStatus.FAILED
            action_required = gate.action_on_failure

        # Generate summary message
        summary_message = self._generate_gate_summary(gate, evaluations, overall_status, overall_score)

        execution_time = (datetime.now() - start_time).total_seconds() * 1000

        result = GateResult(
            gate=gate,
            evaluations=evaluations,
            overall_status=overall_status,
            overall_score=overall_score,
            action_required=action_required,
            summary_message=summary_message,
            execution_time_ms=execution_time
        )

        # Trigger callbacks
        await self._trigger_gate_callbacks(result)

        self.logger.info(f"Gate evaluation completed: {gate_name} - {overall_status.value} "
                        f"(score: {overall_score:.2f})")

        return result

    async def _evaluate_condition(self, condition: GateCondition,
                                metrics: Dict[str, Any]) -> GateEvaluation:
        """Evaluate a single gate condition."""
        # Extract metric value
        metric_value = self._extract_metric_value(condition.metric, metrics)

        if metric_value is None:
            return GateEvaluation(
                condition=condition,
                actual_value=None,
                expected_value=condition.threshold,
                status=GateStatus.ERROR,
                score=0.0,
                message=f"Metric '{condition.metric}' not found in provided data"
            )

        # Evaluate condition
        passed, is_warning = self._evaluate_condition_logic(
            condition.operator, metric_value, condition.threshold, condition.warning_threshold
        )

        # Calculate score
        score = self._calculate_condition_score(condition, metric_value, passed, is_warning)

        # Determine status
        if passed and not is_warning:
            status = GateStatus.PASSED
        elif is_warning:
            status = GateStatus.WARNING
        else:
            status = GateStatus.FAILED

        # Generate message
        message = self._generate_condition_message(condition, metric_value, status)

        return GateEvaluation(
            condition=condition,
            actual_value=metric_value,
            expected_value=condition.threshold,
            status=status,
            score=score,
            message=message
        )

    def _extract_metric_value(self, metric_path: str, metrics: Dict[str, Any]) -> Any:
        """Extract metric value from nested metrics dictionary."""
        parts = metric_path.split('.')
        current = metrics

        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None

        return current

    def _evaluate_condition_logic(self, operator: ComparisonOperator,
                                actual: Any, threshold: Any,
                                warning_threshold: Optional[Any] = None) -> tuple[bool, bool]:
        """Evaluate condition logic and return (passed, is_warning)."""
        # Check warning threshold first
        is_warning = False
        if warning_threshold is not None:
            warning_result = self._compare_values(operator, actual, warning_threshold)
            if not warning_result:  # Warning threshold violated
                is_warning = True

        # Check main threshold
        passed = self._compare_values(operator, actual, threshold)

        return passed, is_warning

    def _compare_values(self, operator: ComparisonOperator, actual: Any, expected: Any) -> bool:
        """Compare two values using the specified operator."""
        try:
            if operator == ComparisonOperator.GREATER_THAN:
                return actual > expected
            elif operator == ComparisonOperator.GREATER_THAN_OR_EQUAL:
                return actual >= expected
            elif operator == ComparisonOperator.LESS_THAN:
                return actual < expected
            elif operator == ComparisonOperator.LESS_THAN_OR_EQUAL:
                return actual <= expected
            elif operator == ComparisonOperator.EQUAL:
                return actual == expected
            elif operator == ComparisonOperator.NOT_EQUAL:
                return actual != expected
            elif operator == ComparisonOperator.BETWEEN:
                if isinstance(expected, list) and len(expected) == 2:
                    return expected[0] <= actual <= expected[1]
                return False
            elif operator == ComparisonOperator.IN:
                return actual in expected
            elif operator == ComparisonOperator.NOT_IN:
                return actual not in expected
            elif operator == ComparisonOperator.MATCHES:
                import re
                return bool(re.match(str(expected), str(actual)))
            elif operator == ComparisonOperator.CONTAINS:
                return str(expected) in str(actual)
            else:
                return False
        except Exception:
            return False

    def _calculate_condition_score(self, condition: GateCondition,
                                 actual_value: Any, passed: bool, is_warning: bool) -> float:
        """Calculate numeric score for condition."""
        if passed and not is_warning:
            return 1.0
        elif is_warning:
            return 0.7
        else:
            # Calculate partial score based on how close to threshold
            try:
                if isinstance(actual_value, (int, float)) and isinstance(condition.threshold, (int, float)):
                    threshold = condition.threshold
                    if condition.operator in [ComparisonOperator.GREATER_THAN, ComparisonOperator.GREATER_THAN_OR_EQUAL]:
                        if actual_value < threshold:
                            ratio = actual_value / threshold if threshold != 0 else 0
                            return max(0, min(0.5, ratio))
                    elif condition.operator in [ComparisonOperator.LESS_THAN, ComparisonOperator.LESS_THAN_OR_EQUAL]:
                        if actual_value > threshold:
                            ratio = threshold / actual_value if actual_value != 0 else 0
                            return max(0, min(0.5, ratio))

                return 0.0
            except Exception:
                return 0.0

    def _generate_condition_message(self, condition: GateCondition,
                                  actual_value: Any, status: GateStatus) -> str:
        """Generate descriptive message for condition evaluation."""
        status_text = status.value.upper()
        operator_text = condition.operator.value

        return (f"{condition.name}: {status_text} - "
                f"actual={actual_value}, expected {operator_text} {condition.threshold}")

    def _generate_gate_summary(self, gate: QualityGate, evaluations: List[GateEvaluation],
                             status: GateStatus, score: float) -> str:
        """Generate summary message for gate evaluation."""
        total = len(evaluations)
        passed = len([e for e in evaluations if e.status == GateStatus.PASSED])
        warnings = len([e for e in evaluations if e.status == GateStatus.WARNING])
        failed = len([e for e in evaluations if e.status == GateStatus.FAILED])

        return (f"Gate '{gate.name}' {status.value.upper()} "
                f"(score: {score:.2f}): {passed}/{total} passed, "
                f"{warnings} warnings, {failed} failed")

    async def _trigger_gate_callbacks(self, result: GateResult):
        """Trigger callbacks for gate evaluation results."""
        callbacks = self.gate_callbacks.get(result.overall_status, [])

        for callback in callbacks:
            try:
                callback(result)
            except Exception as e:
                self.logger.error(f"Gate callback failed: {str(e)}")

    async def validate_pipeline(self, pipeline_id: str, metrics: Dict[str, Any],
                              gate_set: Optional[str] = None,
                              gate_names: Optional[List[str]] = None) -> PipelineValidation:
        """
        Validate entire pipeline through quality gates.

        Args:
            pipeline_id: Identifier for the pipeline
            metrics: Metrics data for evaluation
            gate_set: Named set of gates to use
            gate_names: Specific gates to evaluate

        Returns:
            Pipeline validation result
        """
        start_time = datetime.now()
        self.logger.info(f"Validating pipeline {pipeline_id}")

        # Determine gates to evaluate
        if gate_names:
            gates_to_evaluate = gate_names
        elif gate_set and gate_set in self.gate_sets:
            gates_to_evaluate = self.gate_sets[gate_set]
        else:
            gates_to_evaluate = list(self.gates.keys())

        # Filter enabled gates and sort by priority
        enabled_gates = [
            (name, self.gates[name]) for name in gates_to_evaluate
            if name in self.gates and self.gates[name].enabled
        ]
        enabled_gates.sort(key=lambda x: x[1].priority)

        gate_results = []
        blocking_gates = []
        warning_gates = []

        # Evaluate each gate
        for gate_name, gate in enabled_gates:
            try:
                result = await self.evaluate_gate(gate_name, metrics)
                gate_results.append(result)

                if result.overall_status == GateStatus.FAILED:
                    if result.action_required == GateAction.BLOCK:
                        blocking_gates.append(gate_name)
                elif result.overall_status == GateStatus.WARNING:
                    warning_gates.append(gate_name)

            except Exception as e:
                self.logger.error(f"Failed to evaluate gate {gate_name}: {str(e)}")

                # Create error result
                error_result = GateResult(
                    gate=gate,
                    evaluations=[],
                    overall_status=GateStatus.ERROR,
                    overall_score=0.0,
                    action_required=GateAction.BLOCK,
                    summary_message=f"Gate evaluation failed: {str(e)}",
                    execution_time_ms=0
                )
                gate_results.append(error_result)
                blocking_gates.append(gate_name)

        # Calculate overall pipeline status and score
        if blocking_gates:
            overall_status = GateStatus.FAILED
        elif warning_gates:
            overall_status = GateStatus.WARNING
        else:
            overall_status = GateStatus.PASSED

        # Calculate weighted overall score
        total_weight = sum(result.gate.priority for result in gate_results)
        if total_weight > 0:
            overall_score = sum(
                result.overall_score * result.gate.priority
                for result in gate_results
            ) / total_weight
        else:
            overall_score = 0.0

        # Generate execution summary
        execution_time = (datetime.now() - start_time).total_seconds()
        execution_summary = {
            'total_gates': len(gate_results),
            'passed_gates': len([r for r in gate_results if r.overall_status == GateStatus.PASSED]),
            'warning_gates': len(warning_gates),
            'failed_gates': len([r for r in gate_results if r.overall_status == GateStatus.FAILED]),
            'error_gates': len([r for r in gate_results if r.overall_status == GateStatus.ERROR]),
            'execution_time_seconds': execution_time
        }

        # Generate recommendations
        recommendations = self._generate_recommendations(gate_results)

        validation = PipelineValidation(
            pipeline_id=pipeline_id,
            gate_results=gate_results,
            overall_status=overall_status,
            overall_score=overall_score,
            blocking_gates=blocking_gates,
            warning_gates=warning_gates,
            execution_summary=execution_summary,
            recommendations=recommendations
        )

        # Store validation history
        self.evaluation_history.append(validation)

        # Save validation result
        await self._save_validation_result(validation)

        self.logger.info(f"Pipeline validation completed: {pipeline_id} - "
                        f"{overall_status.value} (score: {overall_score:.2f})")

        return validation

    def _generate_recommendations(self, gate_results: List[GateResult]) -> List[str]:
        """Generate recommendations based on gate results."""
        recommendations = []

        for result in gate_results:
            if result.overall_status in [GateStatus.FAILED, GateStatus.WARNING]:
                gate_type = result.gate.gate_type

                if gate_type == GateType.COVERAGE:
                    recommendations.append("Increase test coverage by adding more unit tests")
                elif gate_type == GateType.SECURITY:
                    recommendations.append("Address security vulnerabilities before deployment")
                elif gate_type == GateType.PERFORMANCE:
                    recommendations.append("Optimize performance bottlenecks identified in benchmarks")
                elif gate_type == GateType.TESTING:
                    recommendations.append("Fix failing tests and improve test reliability")

                # Add specific condition recommendations
                for evaluation in result.evaluations:
                    if evaluation.status == GateStatus.FAILED:
                        recommendations.append(
                            f"Fix condition '{evaluation.condition.name}': {evaluation.message}"
                        )

        return list(set(recommendations))  # Remove duplicates

    async def _save_validation_result(self, validation: PipelineValidation):
        """Save validation result to storage."""
        results_dir = self.work_dir / "results"
        results_dir.mkdir(exist_ok=True)

        # Save individual validation
        result_file = results_dir / f"validation_{validation.pipeline_id}_{validation.timestamp.strftime('%Y%m%d_%H%M%S')}.json"

        with open(result_file, 'w') as f:
            json.dump(validation.to_dict(), f, indent=2, default=str)

        # Update history file
        history_file = self.work_dir / "validation_history.json"

        # Keep last 100 validations
        recent_history = self.evaluation_history[-100:]
        history_data = [v.to_dict() for v in recent_history]

        with open(history_file, 'w') as f:
            json.dump(history_data, f, indent=2, default=str)

    def get_gate_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Get quality gate statistics over time period."""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)

        recent_validations = [
            v for v in self.evaluation_history
            if v.timestamp >= cutoff_date
        ]

        if not recent_validations:
            return {'error': 'No recent validation data available'}

        # Overall statistics
        total_validations = len(recent_validations)
        passed_validations = len([v for v in recent_validations if v.overall_status == GateStatus.PASSED])
        failed_validations = len([v for v in recent_validations if v.overall_status == GateStatus.FAILED])
        warning_validations = len([v for v in recent_validations if v.overall_status == GateStatus.WARNING])

        # Gate-specific statistics
        gate_stats = {}
        for gate_name in self.gates.keys():
            gate_results = []
            for validation in recent_validations:
                for result in validation.gate_results:
                    if result.gate.name == gate_name:
                        gate_results.append(result)

            if gate_results:
                gate_stats[gate_name] = {
                    'total_evaluations': len(gate_results),
                    'success_rate': len([r for r in gate_results if r.overall_status == GateStatus.PASSED]) / len(gate_results),
                    'average_score': statistics.mean([r.overall_score for r in gate_results]),
                    'average_execution_time_ms': statistics.mean([r.execution_time_ms for r in gate_results])
                }

        return {
            'period_days': days,
            'total_validations': total_validations,
            'success_rate': passed_validations / total_validations if total_validations > 0 else 0,
            'status_breakdown': {
                'passed': passed_validations,
                'failed': failed_validations,
                'warnings': warning_validations
            },
            'gate_statistics': gate_stats,
            'average_pipeline_score': statistics.mean([v.overall_score for v in recent_validations]) if recent_validations else 0
        }

    def export_configuration(self, output_path: Path):
        """Export current gate configuration to file."""
        config = {
            'gates': {
                name: {
                    'type': gate.gate_type.value,
                    'description': gate.description,
                    'enabled': gate.enabled,
                    'priority': gate.priority,
                    'required_score': gate.required_score,
                    'action_on_failure': gate.action_on_failure.value,
                    'action_on_warning': gate.action_on_warning.value,
                    'tags': list(gate.tags),
                    'conditions': [
                        {
                            'name': condition.name,
                            'metric': condition.metric,
                            'operator': condition.operator.value,
                            'threshold': condition.threshold,
                            'weight': condition.weight,
                            'description': condition.description,
                            'enabled': condition.enabled,
                            'warning_threshold': condition.warning_threshold,
                            'tags': list(condition.tags)
                        }
                        for condition in gate.conditions
                    ]
                }
                for name, gate in self.gates.items()
            },
            'gate_sets': self.gate_sets
        }

        with open(output_path, 'w') as f:
            if output_path.suffix in ['.yaml', '.yml']:
                yaml.dump(config, f, default_flow_style=False, indent=2)
            else:
                json.dump(config, f, indent=2)

        self.logger.info(f"Configuration exported to {output_path}")

    async def cleanup(self):
        """Cleanup gate engine resources."""
        self.logger.info("Cleaning up quality gate engine")

        # Save final configuration
        config_file = self.work_dir / "quality_gates_config.yaml"
        self.export_configuration(config_file)


# Factory function
def create_quality_gate_engine(config_path: Optional[str] = None,
                             work_dir: str = "quality_gates") -> QualityGateEngine:
    """
    Create quality gate engine with optional configuration.

    Args:
        config_path: Path to configuration file
        work_dir: Working directory

    Returns:
        Configured quality gate engine
    """
    config_path_obj = Path(config_path) if config_path else None
    return QualityGateEngine(config_path_obj, Path(work_dir))


# CLI integration
async def main():
    """Main CLI entry point for quality gates."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Quality Gates")
    parser.add_argument("--config", help="Configuration file path")
    parser.add_argument("--metrics", required=True, help="Metrics file path")
    parser.add_argument("--pipeline-id", required=True, help="Pipeline identifier")
    parser.add_argument("--gate-set", help="Gate set to use")
    parser.add_argument("--work-dir", default="quality_gates", help="Working directory")

    args = parser.parse_args()

    # Create engine
    engine = create_quality_gate_engine(args.config, args.work_dir)

    try:
        # Load metrics
        with open(args.metrics, 'r') as f:
            metrics = json.load(f)

        # Validate pipeline
        validation = await engine.validate_pipeline(
            args.pipeline_id, metrics, args.gate_set
        )

        # Print results
        print(f"\nQuality Gate Validation Results:")
        print(f"Pipeline ID: {validation.pipeline_id}")
        print(f"Overall Status: {validation.overall_status.value.upper()}")
        print(f"Overall Score: {validation.overall_score:.2f}")
        print(f"Execution Time: {validation.execution_summary['execution_time_seconds']:.2f}s")

        if validation.blocking_gates:
            print(f"\nBlocking Gates: {', '.join(validation.blocking_gates)}")

        if validation.warning_gates:
            print(f"Warning Gates: {', '.join(validation.warning_gates)}")

        if validation.recommendations:
            print(f"\nRecommendations:")
            for rec in validation.recommendations:
                print(f"  - {rec}")

        # Exit with appropriate code
        if validation.overall_status == GateStatus.FAILED:
            exit(1)
        elif validation.overall_status == GateStatus.WARNING:
            exit(2)
        else:
            exit(0)

    finally:
        await engine.cleanup()


if __name__ == "__main__":
    asyncio.run(main())