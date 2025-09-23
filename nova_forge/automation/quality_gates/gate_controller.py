"""
Quality Gate Controller for Nova Forge Code Review System

This module manages quality gates enforcement and provides centralized
control over code quality thresholds and policies.
"""

import logging
import os
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import yaml

from ..code_review.review_engine import ReviewReport, ReviewFinding, ReviewSeverity


class GateStatus(Enum):
    """Status of a quality gate."""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"


@dataclass
class QualityGate:
    """Represents a quality gate with its criteria."""
    id: str
    name: str
    description: str
    enabled: bool
    threshold_type: str  # 'max', 'min', 'exact'
    threshold_value: Any
    metric_path: str  # Path to metric in report (e.g., 'metrics.total_findings')
    severity: str = "error"  # 'error', 'warning', 'info'
    category: Optional[str] = None


@dataclass
class GateResult:
    """Result of a quality gate evaluation."""
    gate_id: str
    gate_name: str
    status: GateStatus
    actual_value: Any
    threshold_value: Any
    message: str
    details: Optional[str] = None


class QualityGateController:
    """
    Controls and manages quality gates for code review reports.

    Quality gates are configurable thresholds that must be met for code
    to be considered acceptable for merge or deployment.
    """

    def __init__(self, config_path: Optional[str] = None):
        """Initialize the quality gate controller."""
        self.logger = logging.getLogger(__name__)
        self.gates = self._load_gates_config(config_path)

    def _load_gates_config(self, config_path: Optional[str] = None) -> List[QualityGate]:
        """Load quality gates configuration."""
        default_gates = self._get_default_gates()

        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    config = yaml.safe_load(f)

                custom_gates = []
                for gate_config in config.get('quality_gates', []):
                    gate = QualityGate(**gate_config)
                    custom_gates.append(gate)

                self.logger.info(f"Loaded {len(custom_gates)} custom quality gates")
                return custom_gates

            except Exception as e:
                self.logger.warning(f"Failed to load config from {config_path}: {e}")
                self.logger.info("Using default quality gates")

        return default_gates

    def _get_default_gates(self) -> List[QualityGate]:
        """Get default quality gates configuration."""
        return [
            # Critical findings gate
            QualityGate(
                id="critical_findings",
                name="No Critical Findings",
                description="No critical severity findings allowed",
                enabled=True,
                threshold_type="max",
                threshold_value=0,
                metric_path="metrics.findings_by_severity.critical",
                severity="error"
            ),

            # High findings gate
            QualityGate(
                id="high_findings",
                name="Limited High Findings",
                description="Maximum 5 high severity findings allowed",
                enabled=True,
                threshold_type="max",
                threshold_value=5,
                metric_path="metrics.findings_by_severity.high",
                severity="error"
            ),

            # Quality score gate
            QualityGate(
                id="quality_score",
                name="Minimum Quality Score",
                description="Quality score must be at least 0.8",
                enabled=True,
                threshold_type="min",
                threshold_value=0.8,
                metric_path="quality_score",
                severity="error"
            ),

            # Security findings gate
            QualityGate(
                id="security_findings",
                name="Limited Security Findings",
                description="Maximum 3 security findings allowed",
                enabled=True,
                threshold_type="max",
                threshold_value=3,
                metric_path="metrics.findings_by_category.security",
                severity="error",
                category="security"
            ),

            # Test coverage gate (warning level)
            QualityGate(
                id="test_coverage",
                name="Test Coverage",
                description="Test coverage should be at least 80%",
                enabled=False,  # Disabled by default as coverage data might not be available
                threshold_type="min",
                threshold_value=0.8,
                metric_path="metrics.test_coverage",
                severity="warning"
            ),

            # Code duplication gate (warning level)
            QualityGate(
                id="code_duplication",
                name="Code Duplication",
                description="Code duplication should be less than 10%",
                enabled=False,  # Disabled by default
                threshold_type="max",
                threshold_value=0.1,
                metric_path="metrics.duplication_ratio",
                severity="warning"
            ),

            # Total findings gate (warning level)
            QualityGate(
                id="total_findings",
                name="Total Findings Limit",
                description="Total findings should be less than 50",
                enabled=True,
                threshold_type="max",
                threshold_value=50,
                metric_path="metrics.total_findings",
                severity="warning"
            ),

            # Clean files ratio gate
            QualityGate(
                id="clean_files_ratio",
                name="Clean Files Ratio",
                description="At least 70% of files should have no findings",
                enabled=True,
                threshold_type="min",
                threshold_value=0.7,
                metric_path="metrics.clean_files_ratio",
                severity="warning"
            )
        ]

    def evaluate_gates(self, report: ReviewReport) -> Tuple[List[GateResult], bool]:
        """
        Evaluate all quality gates against a review report.

        Args:
            report: ReviewReport to evaluate

        Returns:
            Tuple of (gate_results, overall_passed)
        """
        self.logger.info(f"Evaluating quality gates for report {report.id}")

        gate_results = []
        overall_passed = True

        for gate in self.gates:
            if not gate.enabled:
                result = GateResult(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    status=GateStatus.SKIPPED,
                    actual_value=None,
                    threshold_value=gate.threshold_value,
                    message=f"Gate '{gate.name}' is disabled"
                )
                gate_results.append(result)
                continue

            try:
                result = self._evaluate_single_gate(gate, report)
                gate_results.append(result)

                # Update overall status
                if result.status == GateStatus.FAILED and gate.severity == "error":
                    overall_passed = False

            except Exception as e:
                self.logger.error(f"Error evaluating gate {gate.id}: {e}")
                result = GateResult(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    status=GateStatus.FAILED,
                    actual_value=None,
                    threshold_value=gate.threshold_value,
                    message=f"Error evaluating gate: {e}"
                )
                gate_results.append(result)
                overall_passed = False

        passed_gates = [r for r in gate_results if r.status == GateStatus.PASSED]
        failed_gates = [r for r in gate_results if r.status == GateStatus.FAILED]

        self.logger.info(
            f"Quality gates evaluation completed: "
            f"{len(passed_gates)} passed, {len(failed_gates)} failed, "
            f"overall: {'PASSED' if overall_passed else 'FAILED'}"
        )

        return gate_results, overall_passed

    def _evaluate_single_gate(self, gate: QualityGate, report: ReviewReport) -> GateResult:
        """Evaluate a single quality gate."""
        # Get actual value from report
        actual_value = self._get_metric_value(report, gate.metric_path)

        # Handle missing metrics
        if actual_value is None:
            if gate.severity == "error":
                return GateResult(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    status=GateStatus.FAILED,
                    actual_value=None,
                    threshold_value=gate.threshold_value,
                    message=f"Required metric '{gate.metric_path}' not found in report"
                )
            else:
                return GateResult(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    status=GateStatus.WARNING,
                    actual_value=None,
                    threshold_value=gate.threshold_value,
                    message=f"Metric '{gate.metric_path}' not available"
                )

        # Evaluate threshold
        passed = self._evaluate_threshold(actual_value, gate.threshold_type, gate.threshold_value)

        status = GateStatus.PASSED if passed else (
            GateStatus.FAILED if gate.severity == "error" else GateStatus.WARNING
        )

        message = self._format_gate_message(gate, actual_value, passed)

        return GateResult(
            gate_id=gate.id,
            gate_name=gate.name,
            status=status,
            actual_value=actual_value,
            threshold_value=gate.threshold_value,
            message=message,
            details=gate.description
        )

    def _get_metric_value(self, report: ReviewReport, metric_path: str) -> Any:
        """Extract metric value from report using dot notation path."""
        try:
            # Convert report to dict for easier navigation
            report_dict = {
                "quality_score": report.quality_score,
                "metrics": report.metrics,
                "findings_count": len(report.findings),
                "files_count": len(report.files_analyzed)
            }

            # Calculate additional metrics
            if report.metrics and "findings_by_severity" in report.metrics:
                severity_counts = report.metrics["findings_by_severity"]
                # Ensure all severity levels are present
                for severity in ["critical", "high", "medium", "low", "info"]:
                    if severity not in severity_counts:
                        severity_counts[severity] = 0

            if report.metrics and "findings_by_category" in report.metrics:
                category_counts = report.metrics["findings_by_category"]
                # Ensure security category is present
                if "security" not in category_counts:
                    category_counts["security"] = 0

            # Calculate clean files ratio
            if "clean_files" in report.metrics and "total_files_analyzed" in report.metrics:
                total_files = report.metrics["total_files_analyzed"]
                clean_files = report.metrics["clean_files"]
                if total_files > 0:
                    if "metrics" not in report_dict:
                        report_dict["metrics"] = {}
                    report_dict["metrics"]["clean_files_ratio"] = clean_files / total_files

            # Navigate the path
            current = report_dict
            for part in metric_path.split('.'):
                if isinstance(current, dict) and part in current:
                    current = current[part]
                else:
                    return None

            return current

        except Exception as e:
            self.logger.debug(f"Error extracting metric {metric_path}: {e}")
            return None

    def _evaluate_threshold(self, actual_value: Any, threshold_type: str, threshold_value: Any) -> bool:
        """Evaluate if actual value meets threshold criteria."""
        try:
            if threshold_type == "max":
                return actual_value <= threshold_value
            elif threshold_type == "min":
                return actual_value >= threshold_value
            elif threshold_type == "exact":
                return actual_value == threshold_value
            else:
                self.logger.warning(f"Unknown threshold type: {threshold_type}")
                return True
        except Exception as e:
            self.logger.error(f"Error evaluating threshold: {e}")
            return False

    def _format_gate_message(self, gate: QualityGate, actual_value: Any, passed: bool) -> str:
        """Format gate evaluation message."""
        status_word = "✅ PASSED" if passed else "❌ FAILED"

        if gate.threshold_type == "max":
            return f"{status_word}: {gate.name} - {actual_value} <= {gate.threshold_value}"
        elif gate.threshold_type == "min":
            return f"{status_word}: {gate.name} - {actual_value} >= {gate.threshold_value}"
        elif gate.threshold_type == "exact":
            return f"{status_word}: {gate.name} - {actual_value} == {gate.threshold_value}"
        else:
            return f"{status_word}: {gate.name} - {actual_value}"

    def get_gate_summary(self, gate_results: List[GateResult]) -> Dict[str, Any]:
        """Generate summary of gate evaluation results."""
        passed_count = sum(1 for r in gate_results if r.status == GateStatus.PASSED)
        failed_count = sum(1 for r in gate_results if r.status == GateStatus.FAILED)
        warning_count = sum(1 for r in gate_results if r.status == GateStatus.WARNING)
        skipped_count = sum(1 for r in gate_results if r.status == GateStatus.SKIPPED)

        return {
            "total_gates": len(gate_results),
            "passed": passed_count,
            "failed": failed_count,
            "warnings": warning_count,
            "skipped": skipped_count,
            "overall_status": "PASSED" if failed_count == 0 else "FAILED",
            "results": [
                {
                    "gate_id": r.gate_id,
                    "gate_name": r.gate_name,
                    "status": r.status.value,
                    "actual_value": r.actual_value,
                    "threshold_value": r.threshold_value,
                    "message": r.message
                }
                for r in gate_results
            ]
        }

    def update_gate_config(self, gate_id: str, updates: Dict[str, Any]) -> bool:
        """Update configuration for a specific gate."""
        for gate in self.gates:
            if gate.id == gate_id:
                for key, value in updates.items():
                    if hasattr(gate, key):
                        setattr(gate, key, value)
                        self.logger.info(f"Updated gate {gate_id}.{key} = {value}")
                    else:
                        self.logger.warning(f"Unknown gate property: {key}")
                return True

        self.logger.error(f"Gate with ID {gate_id} not found")
        return False

    def add_custom_gate(self, gate: QualityGate) -> None:
        """Add a custom quality gate."""
        self.gates.append(gate)
        self.logger.info(f"Added custom gate: {gate.id}")

    def remove_gate(self, gate_id: str) -> bool:
        """Remove a quality gate."""
        original_count = len(self.gates)
        self.gates = [g for g in self.gates if g.id != gate_id]

        if len(self.gates) < original_count:
            self.logger.info(f"Removed gate: {gate_id}")
            return True
        else:
            self.logger.warning(f"Gate {gate_id} not found for removal")
            return False

    def export_config(self, output_path: str) -> None:
        """Export current gates configuration to YAML file."""
        config = {
            "quality_gates": [
                {
                    "id": gate.id,
                    "name": gate.name,
                    "description": gate.description,
                    "enabled": gate.enabled,
                    "threshold_type": gate.threshold_type,
                    "threshold_value": gate.threshold_value,
                    "metric_path": gate.metric_path,
                    "severity": gate.severity,
                    "category": gate.category
                }
                for gate in self.gates
            ]
        }

        with open(output_path, 'w') as f:
            yaml.dump(config, f, default_flow_style=False, indent=2)

        self.logger.info(f"Exported gates configuration to {output_path}")