"""
Threshold Manager for Nova Forge Quality Gates

This module manages dynamic threshold adjustment and adaptive quality gates
based on project history, team performance, and code complexity metrics.
"""

import logging
import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from statistics import mean, median
import sqlite3

from .gate_controller import QualityGate, GateResult


@dataclass
class ThresholdAdjustment:
    """Represents a threshold adjustment recommendation."""
    gate_id: str
    current_value: Any
    suggested_value: Any
    reason: str
    confidence: float
    impact: str  # 'low', 'medium', 'high'


@dataclass
class ProjectMetrics:
    """Historical project metrics for threshold calculation."""
    avg_quality_score: float
    avg_findings_per_file: float
    avg_critical_findings: float
    avg_high_findings: float
    avg_security_findings: float
    total_reviews: int
    timeframe_days: int


class ThresholdManager:
    """
    Manages adaptive quality gate thresholds based on project history
    and performance trends.
    """

    def __init__(self, db_path: Optional[str] = None):
        """Initialize the threshold manager."""
        self.logger = logging.getLogger(__name__)
        self.db_path = db_path or "quality_metrics.db"
        self._init_database()

    def _init_database(self) -> None:
        """Initialize SQLite database for storing metrics history."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Create tables for storing review history
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS review_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_id TEXT UNIQUE,
                    timestamp TEXT,
                    quality_score REAL,
                    total_findings INTEGER,
                    critical_findings INTEGER,
                    high_findings INTEGER,
                    medium_findings INTEGER,
                    low_findings INTEGER,
                    security_findings INTEGER,
                    files_analyzed INTEGER,
                    commit_hash TEXT,
                    branch TEXT,
                    author TEXT
                )
            """)

            # Create table for gate results history
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS gate_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_id TEXT,
                    gate_id TEXT,
                    gate_name TEXT,
                    status TEXT,
                    actual_value TEXT,
                    threshold_value TEXT,
                    timestamp TEXT,
                    FOREIGN KEY (report_id) REFERENCES review_history (report_id)
                )
            """)

            # Create table for threshold adjustments
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS threshold_adjustments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gate_id TEXT,
                    old_threshold TEXT,
                    new_threshold TEXT,
                    reason TEXT,
                    timestamp TEXT,
                    applied BOOLEAN DEFAULT FALSE
                )
            """)

            conn.commit()
            conn.close()

            self.logger.info(f"Initialized metrics database at {self.db_path}")

        except Exception as e:
            self.logger.error(f"Failed to initialize database: {e}")
            raise

    def store_review_results(
        self,
        report_id: str,
        metrics: Dict[str, Any],
        gate_results: List[GateResult],
        commit_hash: Optional[str] = None,
        branch: Optional[str] = None,
        author: Optional[str] = None
    ) -> None:
        """Store review results in the database for historical analysis."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Extract metrics with defaults
            quality_score = metrics.get('quality_score', 0.0)
            total_findings = metrics.get('metrics', {}).get('total_findings', 0)

            findings_by_severity = metrics.get('metrics', {}).get('findings_by_severity', {})
            critical_findings = findings_by_severity.get('critical', 0)
            high_findings = findings_by_severity.get('high', 0)
            medium_findings = findings_by_severity.get('medium', 0)
            low_findings = findings_by_severity.get('low', 0)

            findings_by_category = metrics.get('metrics', {}).get('findings_by_category', {})
            security_findings = findings_by_category.get('security', 0)

            files_analyzed = metrics.get('metrics', {}).get('total_files_analyzed', 0)

            # Store review summary
            cursor.execute("""
                INSERT OR REPLACE INTO review_history
                (report_id, timestamp, quality_score, total_findings,
                 critical_findings, high_findings, medium_findings, low_findings,
                 security_findings, files_analyzed, commit_hash, branch, author)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                report_id, datetime.utcnow().isoformat(), quality_score, total_findings,
                critical_findings, high_findings, medium_findings, low_findings,
                security_findings, files_analyzed, commit_hash, branch, author
            ))

            # Store gate results
            for gate_result in gate_results:
                cursor.execute("""
                    INSERT INTO gate_history
                    (report_id, gate_id, gate_name, status, actual_value, threshold_value, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    report_id, gate_result.gate_id, gate_result.gate_name,
                    gate_result.status.value, str(gate_result.actual_value),
                    str(gate_result.threshold_value), datetime.utcnow().isoformat()
                ))

            conn.commit()
            conn.close()

            self.logger.debug(f"Stored review results for {report_id}")

        except Exception as e:
            self.logger.error(f"Failed to store review results: {e}")

    def get_project_metrics(self, days: int = 30) -> ProjectMetrics:
        """Get aggregated project metrics for the specified timeframe."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

            cursor.execute("""
                SELECT quality_score, total_findings, critical_findings,
                       high_findings, security_findings, files_analyzed
                FROM review_history
                WHERE timestamp > ?
                ORDER BY timestamp DESC
            """, (cutoff_date,))

            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return ProjectMetrics(
                    avg_quality_score=1.0,
                    avg_findings_per_file=0.0,
                    avg_critical_findings=0.0,
                    avg_high_findings=0.0,
                    avg_security_findings=0.0,
                    total_reviews=0,
                    timeframe_days=days
                )

            # Calculate averages
            quality_scores = [row[0] for row in rows if row[0] is not None]
            total_findings = [row[1] for row in rows if row[1] is not None]
            critical_findings = [row[2] for row in rows if row[2] is not None]
            high_findings = [row[3] for row in rows if row[3] is not None]
            security_findings = [row[4] for row in rows if row[4] is not None]
            files_analyzed = [row[5] for row in rows if row[5] is not None and row[5] > 0]

            # Calculate findings per file
            findings_per_file = []
            for i, total in enumerate(total_findings):
                if i < len(files_analyzed) and files_analyzed[i] > 0:
                    findings_per_file.append(total / files_analyzed[i])

            return ProjectMetrics(
                avg_quality_score=mean(quality_scores) if quality_scores else 1.0,
                avg_findings_per_file=mean(findings_per_file) if findings_per_file else 0.0,
                avg_critical_findings=mean(critical_findings) if critical_findings else 0.0,
                avg_high_findings=mean(high_findings) if high_findings else 0.0,
                avg_security_findings=mean(security_findings) if security_findings else 0.0,
                total_reviews=len(rows),
                timeframe_days=days
            )

        except Exception as e:
            self.logger.error(f"Failed to get project metrics: {e}")
            return ProjectMetrics(
                avg_quality_score=1.0,
                avg_findings_per_file=0.0,
                avg_critical_findings=0.0,
                avg_high_findings=0.0,
                avg_security_findings=0.0,
                total_reviews=0,
                timeframe_days=days
            )

    def analyze_gate_performance(self, gate_id: str, days: int = 30) -> Dict[str, Any]:
        """Analyze historical performance of a specific quality gate."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

            cursor.execute("""
                SELECT status, actual_value, threshold_value, timestamp
                FROM gate_history
                WHERE gate_id = ? AND timestamp > ?
                ORDER BY timestamp DESC
            """, (gate_id, cutoff_date))

            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return {
                    "gate_id": gate_id,
                    "total_evaluations": 0,
                    "pass_rate": 0.0,
                    "trend": "stable"
                }

            # Calculate statistics
            total_evaluations = len(rows)
            passed_evaluations = sum(1 for row in rows if row[0] == "passed")
            pass_rate = passed_evaluations / total_evaluations

            # Analyze trend (last 10 vs previous 10)
            recent_results = rows[:10] if len(rows) >= 10 else rows
            older_results = rows[10:20] if len(rows) >= 20 else []

            trend = "stable"
            if older_results:
                recent_pass_rate = sum(1 for r in recent_results if r[0] == "passed") / len(recent_results)
                older_pass_rate = sum(1 for r in older_results if r[0] == "passed") / len(older_results)

                if recent_pass_rate > older_pass_rate + 0.1:
                    trend = "improving"
                elif recent_pass_rate < older_pass_rate - 0.1:
                    trend = "declining"

            # Get actual values for threshold analysis
            actual_values = []
            for row in rows:
                if row[1] and row[1] != "None":
                    try:
                        actual_values.append(float(row[1]))
                    except ValueError:
                        pass

            return {
                "gate_id": gate_id,
                "total_evaluations": total_evaluations,
                "pass_rate": pass_rate,
                "trend": trend,
                "avg_actual_value": mean(actual_values) if actual_values else None,
                "median_actual_value": median(actual_values) if actual_values else None,
                "recent_failures": sum(1 for r in recent_results if r[0] == "failed")
            }

        except Exception as e:
            self.logger.error(f"Failed to analyze gate performance: {e}")
            return {"gate_id": gate_id, "error": str(e)}

    def suggest_threshold_adjustments(
        self,
        current_gates: List[QualityGate],
        target_pass_rate: float = 0.8
    ) -> List[ThresholdAdjustment]:
        """Suggest threshold adjustments based on historical data."""
        suggestions = []

        for gate in current_gates:
            if not gate.enabled:
                continue

            # Get gate performance
            performance = self.analyze_gate_performance(gate.id)

            if performance.get("total_evaluations", 0) < 10:
                # Not enough data for meaningful adjustments
                continue

            current_pass_rate = performance.get("pass_rate", 1.0)
            avg_actual = performance.get("avg_actual_value")

            if avg_actual is None:
                continue

            suggestion = self._calculate_threshold_adjustment(
                gate, current_pass_rate, avg_actual, target_pass_rate
            )

            if suggestion:
                suggestions.append(suggestion)

        return suggestions

    def _calculate_threshold_adjustment(
        self,
        gate: QualityGate,
        current_pass_rate: float,
        avg_actual_value: float,
        target_pass_rate: float
    ) -> Optional[ThresholdAdjustment]:
        """Calculate threshold adjustment for a specific gate."""

        # If pass rate is already good, no adjustment needed
        if abs(current_pass_rate - target_pass_rate) < 0.1:
            return None

        current_threshold = gate.threshold_value

        try:
            if gate.threshold_type == "max":
                # For max thresholds, if pass rate is too low, increase threshold
                if current_pass_rate < target_pass_rate:
                    # Increase threshold to be more permissive
                    adjustment_factor = 1.2 if current_pass_rate < 0.5 else 1.1
                    suggested_value = max(current_threshold * adjustment_factor, avg_actual_value * 1.1)
                    reason = f"Low pass rate ({current_pass_rate:.1%}), increasing threshold for {target_pass_rate:.0%} target"
                    confidence = 0.8 if current_pass_rate < 0.5 else 0.6
                    impact = "high" if current_pass_rate < 0.5 else "medium"
                else:
                    # Pass rate is too high, consider making threshold stricter
                    if current_pass_rate > 0.95:
                        adjustment_factor = 0.9
                        suggested_value = min(current_threshold * adjustment_factor, avg_actual_value * 0.9)
                        reason = f"Very high pass rate ({current_pass_rate:.1%}), making threshold stricter"
                        confidence = 0.6
                        impact = "low"
                    else:
                        return None

            elif gate.threshold_type == "min":
                # For min thresholds, if pass rate is too low, decrease threshold
                if current_pass_rate < target_pass_rate:
                    # Decrease threshold to be more permissive
                    adjustment_factor = 0.9 if current_pass_rate < 0.5 else 0.95
                    suggested_value = min(current_threshold * adjustment_factor, avg_actual_value * 0.9)
                    reason = f"Low pass rate ({current_pass_rate:.1%}), decreasing threshold for {target_pass_rate:.0%} target"
                    confidence = 0.8 if current_pass_rate < 0.5 else 0.6
                    impact = "high" if current_pass_rate < 0.5 else "medium"
                else:
                    # Pass rate is too high, consider making threshold stricter
                    if current_pass_rate > 0.95:
                        adjustment_factor = 1.1
                        suggested_value = max(current_threshold * adjustment_factor, avg_actual_value * 1.1)
                        reason = f"Very high pass rate ({current_pass_rate:.1%}), making threshold stricter"
                        confidence = 0.6
                        impact = "low"
                    else:
                        return None
            else:
                return None

            # Don't suggest changes that are too small
            if isinstance(current_threshold, (int, float)) and isinstance(suggested_value, (int, float)):
                if abs(suggested_value - current_threshold) / current_threshold < 0.05:
                    return None

            return ThresholdAdjustment(
                gate_id=gate.id,
                current_value=current_threshold,
                suggested_value=round(suggested_value, 3) if isinstance(suggested_value, float) else suggested_value,
                reason=reason,
                confidence=confidence,
                impact=impact
            )

        except Exception as e:
            self.logger.error(f"Error calculating adjustment for {gate.id}: {e}")
            return None

    def apply_threshold_adjustment(
        self,
        adjustment: ThresholdAdjustment,
        gates: List[QualityGate]
    ) -> bool:
        """Apply a threshold adjustment to the gates configuration."""
        try:
            for gate in gates:
                if gate.id == adjustment.gate_id:
                    old_threshold = gate.threshold_value
                    gate.threshold_value = adjustment.suggested_value

                    # Store the adjustment in database
                    conn = sqlite3.connect(self.db_path)
                    cursor = conn.cursor()

                    cursor.execute("""
                        INSERT INTO threshold_adjustments
                        (gate_id, old_threshold, new_threshold, reason, timestamp, applied)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        adjustment.gate_id, str(old_threshold), str(adjustment.suggested_value),
                        adjustment.reason, datetime.utcnow().isoformat(), True
                    ))

                    conn.commit()
                    conn.close()

                    self.logger.info(
                        f"Applied threshold adjustment for {adjustment.gate_id}: "
                        f"{old_threshold} -> {adjustment.suggested_value}"
                    )
                    return True

            self.logger.error(f"Gate {adjustment.gate_id} not found for adjustment")
            return False

        except Exception as e:
            self.logger.error(f"Failed to apply threshold adjustment: {e}")
            return False

    def get_adjustment_history(self, days: int = 90) -> List[Dict[str, Any]]:
        """Get history of threshold adjustments."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

            cursor.execute("""
                SELECT gate_id, old_threshold, new_threshold, reason, timestamp, applied
                FROM threshold_adjustments
                WHERE timestamp > ?
                ORDER BY timestamp DESC
            """, (cutoff_date,))

            rows = cursor.fetchall()
            conn.close()

            return [
                {
                    "gate_id": row[0],
                    "old_threshold": row[1],
                    "new_threshold": row[2],
                    "reason": row[3],
                    "timestamp": row[4],
                    "applied": bool(row[5])
                }
                for row in rows
            ]

        except Exception as e:
            self.logger.error(f"Failed to get adjustment history: {e}")
            return []

    def export_metrics_report(self, output_path: str, days: int = 30) -> None:
        """Export comprehensive metrics report to JSON."""
        try:
            project_metrics = self.get_project_metrics(days)

            # Get all unique gate IDs from history
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT gate_id FROM gate_history")
            gate_ids = [row[0] for row in cursor.fetchall()]
            conn.close()

            gate_performances = {}
            for gate_id in gate_ids:
                gate_performances[gate_id] = self.analyze_gate_performance(gate_id, days)

            adjustment_history = self.get_adjustment_history(days)

            report = {
                "generated_at": datetime.utcnow().isoformat(),
                "timeframe_days": days,
                "project_metrics": asdict(project_metrics),
                "gate_performances": gate_performances,
                "adjustment_history": adjustment_history,
                "summary": {
                    "total_reviews": project_metrics.total_reviews,
                    "avg_quality_score": project_metrics.avg_quality_score,
                    "gates_analyzed": len(gate_performances),
                    "adjustments_made": len([a for a in adjustment_history if a["applied"]])
                }
            }

            with open(output_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)

            self.logger.info(f"Exported metrics report to {output_path}")

        except Exception as e:
            self.logger.error(f"Failed to export metrics report: {e}")
            raise