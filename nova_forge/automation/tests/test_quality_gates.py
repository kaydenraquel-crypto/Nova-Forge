"""
Test suite for Nova Forge Quality Gates
"""

import pytest
import tempfile
import json
from pathlib import Path
from unittest.mock import Mock, MagicMock

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from quality_gates.gate_controller import QualityGateController, QualityGate, GateResult, GateStatus
from quality_gates.threshold_manager import ThresholdManager, ThresholdAdjustment, ProjectMetrics
from code_review.review_engine import ReviewReport, ReviewFinding, ReviewSeverity, ReviewCategory


class TestQualityGateController:
    """Test cases for QualityGateController class."""

    @pytest.fixture
    def sample_gates(self):
        """Create sample quality gates for testing."""
        return [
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
            QualityGate(
                id="total_findings",
                name="Total Findings Limit",
                description="Total findings should be less than 50",
                enabled=True,
                threshold_type="max",
                threshold_value=50,
                metric_path="metrics.total_findings",
                severity="warning"
            )
        ]

    @pytest.fixture
    def gate_controller(self, sample_gates):
        """Create a gate controller instance with sample gates."""
        controller = QualityGateController()
        controller.gates = sample_gates
        return controller

    @pytest.fixture
    def sample_report(self):
        """Create a sample review report for testing."""
        findings = [
            ReviewFinding(
                id="finding_1",
                file_path="test.py",
                line_number=10,
                column=5,
                severity=ReviewSeverity.HIGH,
                category=ReviewCategory.SECURITY,
                rule_id="SEC_001",
                message="Security issue",
                description="Security vulnerability found"
            ),
            ReviewFinding(
                id="finding_2",
                file_path="test.py",
                line_number=20,
                column=1,
                severity=ReviewSeverity.MEDIUM,
                category=ReviewCategory.STYLE,
                rule_id="STYLE_001",
                message="Style issue",
                description="Code style violation"
            )
        ]

        metrics = {
            "total_findings": 2,
            "findings_by_severity": {
                "critical": 0,
                "high": 1,
                "medium": 1,
                "low": 0,
                "info": 0
            },
            "findings_by_category": {
                "security": 1,
                "style": 1
            },
            "total_files_analyzed": 1,
            "clean_files": 0
        }

        return ReviewReport(
            id="test_report",
            commit_hash="abc123",
            branch="main",
            author="test@example.com",
            timestamp="2023-01-01T00:00:00Z",
            files_analyzed=["test.py"],
            findings=findings,
            metrics=metrics,
            quality_score=0.85,
            passed_gates=[],
            failed_gates=[]
        )

    def test_gate_controller_initialization(self):
        """Test quality gate controller initialization."""
        controller = QualityGateController()
        assert controller is not None
        assert len(controller.gates) > 0

        # Check default gates are present
        gate_ids = [gate.id for gate in controller.gates]
        assert "critical_findings" in gate_ids
        assert "quality_score" in gate_ids

    def test_custom_config_loading(self):
        """Test loading custom gate configuration."""
        config_data = {
            "quality_gates": [
                {
                    "id": "custom_gate",
                    "name": "Custom Gate",
                    "description": "Custom test gate",
                    "enabled": True,
                    "threshold_type": "max",
                    "threshold_value": 10,
                    "metric_path": "metrics.custom_metric",
                    "severity": "warning"
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            import yaml
            yaml.dump(config_data, f)
            config_path = f.name

        try:
            controller = QualityGateController(config_path)
            assert len(controller.gates) == 1
            assert controller.gates[0].id == "custom_gate"
        finally:
            import os
            os.unlink(config_path)

    def test_evaluate_gates_all_passing(self, gate_controller, sample_report):
        """Test gate evaluation when all gates pass."""
        # Modify report to pass all gates
        sample_report.quality_score = 0.9  # Above 0.8 threshold
        sample_report.metrics["findings_by_severity"]["critical"] = 0
        sample_report.metrics["total_findings"] = 2  # Below 50 threshold

        gate_results, overall_passed = gate_controller.evaluate_gates(sample_report)

        assert overall_passed is True
        assert len(gate_results) == 3

        passed_gates = [r for r in gate_results if r.status == GateStatus.PASSED]
        assert len(passed_gates) == 3

    def test_evaluate_gates_with_failures(self, gate_controller, sample_report):
        """Test gate evaluation when some gates fail."""
        # Set critical findings to fail the critical gate
        sample_report.metrics["findings_by_severity"]["critical"] = 2
        sample_report.quality_score = 0.6  # Below 0.8 threshold

        gate_results, overall_passed = gate_controller.evaluate_gates(sample_report)

        assert overall_passed is False

        failed_gates = [r for r in gate_results if r.status == GateStatus.FAILED]
        assert len(failed_gates) >= 2  # At least critical_findings and quality_score

        # Check specific gate failures
        critical_gate_result = next(
            (r for r in gate_results if r.gate_id == "critical_findings"), None
        )
        assert critical_gate_result is not None
        assert critical_gate_result.status == GateStatus.FAILED

    def test_evaluate_gates_disabled_gate(self, gate_controller, sample_report):
        """Test that disabled gates are skipped."""
        # Disable the total_findings gate
        for gate in gate_controller.gates:
            if gate.id == "total_findings":
                gate.enabled = False

        gate_results, overall_passed = gate_controller.evaluate_gates(sample_report)

        skipped_gates = [r for r in gate_results if r.status == GateStatus.SKIPPED]
        assert len(skipped_gates) == 1
        assert skipped_gates[0].gate_id == "total_findings"

    def test_metric_extraction(self, gate_controller, sample_report):
        """Test metric value extraction from report."""
        # Test extracting different metric paths
        test_cases = [
            ("quality_score", 0.85),
            ("metrics.total_findings", 2),
            ("metrics.findings_by_severity.critical", 0),
            ("metrics.findings_by_severity.high", 1),
            ("metrics.nonexistent", None)
        ]

        for metric_path, expected_value in test_cases:
            actual_value = gate_controller._get_metric_value(sample_report, metric_path)
            assert actual_value == expected_value, f"Metric {metric_path} should be {expected_value}"

    def test_threshold_evaluation(self, gate_controller):
        """Test threshold evaluation logic."""
        test_cases = [
            # (actual_value, threshold_type, threshold_value, expected_result)
            (5, "max", 10, True),    # 5 <= 10
            (15, "max", 10, False),  # 15 > 10
            (0.8, "min", 0.7, True), # 0.8 >= 0.7
            (0.6, "min", 0.7, False), # 0.6 < 0.7
            (42, "exact", 42, True),  # 42 == 42
            (41, "exact", 42, False)  # 41 != 42
        ]

        for actual, threshold_type, threshold_value, expected in test_cases:
            result = gate_controller._evaluate_threshold(actual, threshold_type, threshold_value)
            assert result == expected

    def test_gate_summary_generation(self, gate_controller, sample_report):
        """Test gate summary report generation."""
        gate_results, _ = gate_controller.evaluate_gates(sample_report)
        summary = gate_controller.get_gate_summary(gate_results)

        assert "total_gates" in summary
        assert "passed" in summary
        assert "failed" in summary
        assert "warnings" in summary
        assert "skipped" in summary
        assert "overall_status" in summary
        assert "results" in summary

        assert summary["total_gates"] == len(gate_results)
        assert isinstance(summary["results"], list)

    def test_gate_config_updates(self, gate_controller):
        """Test updating gate configuration."""
        # Test updating existing gate
        success = gate_controller.update_gate_config("critical_findings", {
            "threshold_value": 1,
            "enabled": False
        })

        assert success is True

        # Find the updated gate
        critical_gate = next(
            (gate for gate in gate_controller.gates if gate.id == "critical_findings"), None
        )
        assert critical_gate is not None
        assert critical_gate.threshold_value == 1
        assert critical_gate.enabled is False

        # Test updating non-existent gate
        success = gate_controller.update_gate_config("nonexistent_gate", {
            "threshold_value": 5
        })
        assert success is False

    def test_custom_gate_management(self, gate_controller):
        """Test adding and removing custom gates."""
        initial_count = len(gate_controller.gates)

        # Add custom gate
        custom_gate = QualityGate(
            id="custom_test_gate",
            name="Custom Test Gate",
            description="Test gate for testing",
            enabled=True,
            threshold_type="max",
            threshold_value=5,
            metric_path="metrics.custom_metric",
            severity="info"
        )

        gate_controller.add_custom_gate(custom_gate)
        assert len(gate_controller.gates) == initial_count + 1

        # Remove the custom gate
        success = gate_controller.remove_gate("custom_test_gate")
        assert success is True
        assert len(gate_controller.gates) == initial_count

        # Try to remove non-existent gate
        success = gate_controller.remove_gate("nonexistent_gate")
        assert success is False

    def test_config_export(self, gate_controller):
        """Test exporting gate configuration."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            export_path = f.name

        try:
            gate_controller.export_config(export_path)

            # Verify file was created and contains expected content
            import yaml
            with open(export_path, 'r') as f:
                exported_config = yaml.safe_load(f)

            assert "quality_gates" in exported_config
            assert len(exported_config["quality_gates"]) == len(gate_controller.gates)

            # Check first gate structure
            first_gate = exported_config["quality_gates"][0]
            expected_fields = ["id", "name", "description", "enabled", "threshold_type",
                             "threshold_value", "metric_path", "severity"]
            for field in expected_fields:
                assert field in first_gate

        finally:
            import os
            os.unlink(export_path)


class TestThresholdManager:
    """Test cases for ThresholdManager class."""

    @pytest.fixture
    def threshold_manager(self):
        """Create a threshold manager instance for testing."""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name

        manager = ThresholdManager(db_path)
        yield manager

        # Cleanup
        import os
        try:
            os.unlink(db_path)
        except OSError:
            pass

    @pytest.fixture
    def sample_metrics(self):
        """Create sample metrics for testing."""
        return {
            'quality_score': 0.75,
            'metrics': {
                'total_findings': 15,
                'findings_by_severity': {
                    'critical': 0,
                    'high': 2,
                    'medium': 8,
                    'low': 5
                },
                'findings_by_category': {
                    'security': 1,
                    'style': 10,
                    'complexity': 4
                },
                'total_files_analyzed': 10
            }
        }

    @pytest.fixture
    def sample_gate_results(self):
        """Create sample gate results for testing."""
        return [
            GateResult(
                gate_id="critical_findings",
                gate_name="No Critical Findings",
                status=GateStatus.PASSED,
                actual_value=0,
                threshold_value=0,
                message="PASSED: No Critical Findings - 0 <= 0"
            ),
            GateResult(
                gate_id="quality_score",
                gate_name="Minimum Quality Score",
                status=GateStatus.FAILED,
                actual_value=0.75,
                threshold_value=0.8,
                message="FAILED: Minimum Quality Score - 0.75 >= 0.8"
            )
        ]

    def test_threshold_manager_initialization(self, threshold_manager):
        """Test threshold manager initialization."""
        assert threshold_manager is not None
        assert threshold_manager.db_path is not None

        # Check that database tables were created
        import sqlite3
        conn = sqlite3.connect(threshold_manager.db_path)
        cursor = conn.cursor()

        # Check if tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()

        expected_tables = ['review_history', 'gate_history', 'threshold_adjustments']
        for table in expected_tables:
            assert table in tables

    def test_store_review_results(self, threshold_manager, sample_metrics, sample_gate_results):
        """Test storing review results in database."""
        threshold_manager.store_review_results(
            report_id="test_report_001",
            metrics=sample_metrics,
            gate_results=sample_gate_results,
            commit_hash="abc123",
            branch="main",
            author="test@example.com"
        )

        # Verify data was stored
        import sqlite3
        conn = sqlite3.connect(threshold_manager.db_path)
        cursor = conn.cursor()

        # Check review history
        cursor.execute("SELECT * FROM review_history WHERE report_id = ?", ("test_report_001",))
        review_row = cursor.fetchone()
        assert review_row is not None
        assert review_row[2] == 0.75  # quality_score

        # Check gate history
        cursor.execute("SELECT * FROM gate_history WHERE report_id = ?", ("test_report_001",))
        gate_rows = cursor.fetchall()
        assert len(gate_rows) == 2

        conn.close()

    def test_get_project_metrics(self, threshold_manager, sample_metrics, sample_gate_results):
        """Test retrieving project metrics."""
        # Store some sample data
        for i in range(5):
            threshold_manager.store_review_results(
                report_id=f"test_report_{i}",
                metrics=sample_metrics,
                gate_results=sample_gate_results
            )

        project_metrics = threshold_manager.get_project_metrics(days=30)

        assert isinstance(project_metrics, ProjectMetrics)
        assert project_metrics.total_reviews == 5
        assert project_metrics.avg_quality_score == 0.75
        assert project_metrics.avg_critical_findings == 0.0
        assert project_metrics.avg_high_findings == 2.0

    def test_analyze_gate_performance(self, threshold_manager, sample_gate_results):
        """Test analyzing gate performance."""
        # Store multiple results for the same gate
        for i in range(10):
            # Alternate between passed and failed
            gate_results = sample_gate_results.copy()
            if i % 2 == 0:
                gate_results[1].status = GateStatus.PASSED

            threshold_manager.store_review_results(
                report_id=f"test_report_{i}",
                metrics={'quality_score': 0.75},
                gate_results=gate_results
            )

        performance = threshold_manager.analyze_gate_performance("quality_score", days=30)

        assert "gate_id" in performance
        assert "total_evaluations" in performance
        assert "pass_rate" in performance
        assert "trend" in performance

        assert performance["gate_id"] == "quality_score"
        assert performance["total_evaluations"] == 10
        assert 0.0 <= performance["pass_rate"] <= 1.0

    def test_suggest_threshold_adjustments(self, threshold_manager):
        """Test threshold adjustment suggestions."""
        # Create sample gates
        gates = [
            QualityGate(
                id="test_gate",
                name="Test Gate",
                description="Test gate for adjustment",
                enabled=True,
                threshold_type="max",
                threshold_value=10,
                metric_path="metrics.test_metric",
                severity="warning"
            )
        ]

        # Store results that would suggest adjustment (low pass rate)
        gate_results = [
            GateResult(
                gate_id="test_gate",
                gate_name="Test Gate",
                status=GateStatus.FAILED,
                actual_value=15,
                threshold_value=10,
                message="Failed test gate"
            )
        ]

        # Store multiple failing results
        for i in range(15):
            threshold_manager.store_review_results(
                report_id=f"adjust_test_{i}",
                metrics={'quality_score': 0.8},
                gate_results=gate_results
            )

        suggestions = threshold_manager.suggest_threshold_adjustments(gates)

        assert isinstance(suggestions, list)
        # Should suggest increasing threshold due to low pass rate
        if suggestions:
            suggestion = suggestions[0]
            assert isinstance(suggestion, ThresholdAdjustment)
            assert suggestion.gate_id == "test_gate"
            assert suggestion.suggested_value > suggestion.current_value

    def test_apply_threshold_adjustment(self, threshold_manager):
        """Test applying threshold adjustments."""
        gates = [
            QualityGate(
                id="adjust_test_gate",
                name="Adjust Test Gate",
                description="Gate for adjustment testing",
                enabled=True,
                threshold_type="max",
                threshold_value=10,
                metric_path="metrics.test_metric",
                severity="warning"
            )
        ]

        adjustment = ThresholdAdjustment(
            gate_id="adjust_test_gate",
            current_value=10,
            suggested_value=15,
            reason="Low pass rate requires adjustment",
            confidence=0.8,
            impact="medium"
        )

        success = threshold_manager.apply_threshold_adjustment(adjustment, gates)
        assert success is True

        # Check that gate was updated
        updated_gate = gates[0]
        assert updated_gate.threshold_value == 15

        # Check that adjustment was recorded in database
        import sqlite3
        conn = sqlite3.connect(threshold_manager.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM threshold_adjustments WHERE gate_id = ?",
            ("adjust_test_gate",)
        )
        adjustment_record = cursor.fetchone()
        assert adjustment_record is not None
        assert adjustment_record[5] == 1  # applied = True

        conn.close()

    def test_get_adjustment_history(self, threshold_manager):
        """Test retrieving adjustment history."""
        # Apply some adjustments
        gates = [
            QualityGate(
                id="history_test_gate",
                name="History Test Gate",
                description="Gate for history testing",
                enabled=True,
                threshold_type="max",
                threshold_value=5,
                metric_path="metrics.test_metric",
                severity="warning"
            )
        ]

        adjustments = [
            ThresholdAdjustment(
                gate_id="history_test_gate",
                current_value=5,
                suggested_value=8,
                reason="First adjustment",
                confidence=0.7,
                impact="low"
            ),
            ThresholdAdjustment(
                gate_id="history_test_gate",
                current_value=8,
                suggested_value=12,
                reason="Second adjustment",
                confidence=0.9,
                impact="medium"
            )
        ]

        for adjustment in adjustments:
            threshold_manager.apply_threshold_adjustment(adjustment, gates)

        history = threshold_manager.get_adjustment_history(days=30)

        assert len(history) == 2
        assert all("gate_id" in record for record in history)
        assert all("reason" in record for record in history)
        assert all(record["applied"] for record in history)

    def test_export_metrics_report(self, threshold_manager, sample_metrics, sample_gate_results):
        """Test exporting comprehensive metrics report."""
        # Store some data
        for i in range(3):
            threshold_manager.store_review_results(
                report_id=f"export_test_{i}",
                metrics=sample_metrics,
                gate_results=sample_gate_results
            )

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            export_path = f.name

        try:
            threshold_manager.export_metrics_report(export_path, days=30)

            # Verify exported file
            with open(export_path, 'r') as f:
                report = json.load(f)

            assert "generated_at" in report
            assert "project_metrics" in report
            assert "gate_performances" in report
            assert "adjustment_history" in report
            assert "summary" in report

            assert report["project_metrics"]["total_reviews"] == 3

        finally:
            import os
            os.unlink(export_path)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])