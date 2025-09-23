"""Comprehensive monitoring logging system."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from sqlmodel import Session

from ..persistence.monitoring_models import MonitoringType, AlertSeverity


class MonitoringLogger:
    """Centralized logging system for monitoring activities."""

    def __init__(self, log_dir: Optional[str] = None):
        self.log_dir = Path(log_dir or "logs/monitoring")
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # Set up structured loggers
        self.setup_loggers()

    def setup_loggers(self) -> None:
        """Set up different loggers for different monitoring aspects."""

        # Main monitoring logger
        self.monitoring_logger = self._create_logger(
            "monitoring",
            self.log_dir / "monitoring.log"
        )

        # Alert logger
        self.alert_logger = self._create_logger(
            "monitoring.alerts",
            self.log_dir / "alerts.log"
        )

        # Compliance logger
        self.compliance_logger = self._create_logger(
            "monitoring.compliance",
            self.log_dir / "compliance.log"
        )

        # Progress logger
        self.progress_logger = self._create_logger(
            "monitoring.progress",
            self.log_dir / "progress.log"
        )

        # Quality logger
        self.quality_logger = self._create_logger(
            "monitoring.quality",
            self.log_dir / "quality.log"
        )

        # Integration logger
        self.integration_logger = self._create_logger(
            "monitoring.integration",
            self.log_dir / "integration.log"
        )

        # Automation logger
        self.automation_logger = self._create_logger(
            "monitoring.automation",
            self.log_dir / "automation.log"
        )

    def _create_logger(self, name: str, log_file: Path) -> logging.Logger:
        """Create a structured logger with JSON formatting."""
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)

        # Remove existing handlers to avoid duplicates
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)

        # Create file handler
        handler = logging.FileHandler(log_file)
        handler.setLevel(logging.INFO)

        # Create JSON formatter
        formatter = StructuredFormatter()
        handler.setFormatter(formatter)

        logger.addHandler(handler)
        logger.propagate = False

        return logger

    def log_monitoring_event(self, event_type: str, details: Dict[str, Any], level: str = "info") -> None:
        """Log a general monitoring event."""
        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": event_type,
            "details": details
        }

        log_method = getattr(self.monitoring_logger, level.lower(), self.monitoring_logger.info)
        log_method(json.dumps(log_entry))

    def log_alert_event(self, alert_id: Optional[int], action: str, alert_data: Dict[str, Any]) -> None:
        """Log alert-related events."""
        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "alert_id": alert_id,
            "action": action,
            "alert_type": alert_data.get("alert_type"),
            "severity": alert_data.get("severity"),
            "title": alert_data.get("title"),
            "details": alert_data
        }

        self.alert_logger.info(json.dumps(log_entry))

    def log_compliance_scan(self, scan_results: List[Dict[str, Any]]) -> None:
        """Log compliance scan results."""
        total_files = len(scan_results)
        compliant_files = len([r for r in scan_results if r.get("is_compliant", False)])

        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "scan_type": "compliance",
            "total_files": total_files,
            "compliant_files": compliant_files,
            "compliance_rate": (compliant_files / total_files * 100) if total_files > 0 else 0,
            "violations": self._extract_violations(scan_results),
            "details": scan_results
        }

        self.compliance_logger.info(json.dumps(log_entry))

    def log_progress_update(self, progress_data: Dict[str, Any]) -> None:
        """Log progress tracking updates."""
        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": "progress_update",
            "velocity": progress_data.get("velocity", 0),
            "tasks_started": progress_data.get("tasks_started", 0),
            "tasks_completed": progress_data.get("tasks_completed", 0),
            "tasks_blocked": progress_data.get("tasks_blocked", 0),
            "agent_utilization": progress_data.get("agent_utilization", 0),
            "bottlenecks": progress_data.get("bottlenecks", []),
            "details": progress_data
        }

        self.progress_logger.info(json.dumps(log_entry))

    def log_quality_metrics(self, quality_results: List[Dict[str, Any]]) -> None:
        """Log quality gate results."""
        passing_gates = len([r for r in quality_results if r.get("is_passing", False)])
        total_gates = len(quality_results)

        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": "quality_assessment",
            "total_gates": total_gates,
            "passing_gates": passing_gates,
            "pass_rate": (passing_gates / total_gates * 100) if total_gates > 0 else 0,
            "failed_metrics": [r["metric_name"] for r in quality_results if not r.get("is_passing", False)],
            "details": quality_results
        }

        self.quality_logger.info(json.dumps(log_entry))

    def log_integration_health(self, health_results: List[Dict[str, Any]]) -> None:
        """Log integration health check results."""
        healthy_integrations = len([r for r in health_results if r.get("is_healthy", False)])
        total_integrations = len(health_results)

        failed_integrations = [
            r["integration_point"] for r in health_results
            if not r.get("is_healthy", False)
        ]

        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": "integration_health_check",
            "total_integrations": total_integrations,
            "healthy_integrations": healthy_integrations,
            "health_rate": (healthy_integrations / total_integrations * 100) if total_integrations > 0 else 0,
            "failed_integrations": failed_integrations,
            "details": health_results
        }

        self.integration_logger.info(json.dumps(log_entry))

    def log_automation_routine(self, routine_name: str, status: str, details: Dict[str, Any]) -> None:
        """Log daily automation routine execution."""
        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "routine_name": routine_name,
            "status": status,
            "execution_time": details.get("execution_time"),
            "actions_completed": details.get("actions_completed", []),
            "errors": details.get("errors", []),
            "details": details
        }

        level = "error" if status == "failed" else "info"
        log_method = getattr(self.automation_logger, level)
        log_method(json.dumps(log_entry))

    def log_playbook_execution(self, playbook_name: str, alert_id: Optional[int], response: Dict[str, Any]) -> None:
        """Log alert playbook execution."""
        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "playbook_name": playbook_name,
            "alert_id": alert_id,
            "response_status": response.get("status"),
            "actions": response.get("actions", []),
            "message": response.get("message"),
            "details": response
        }

        self.alert_logger.info(json.dumps(log_entry))

    def log_system_health_snapshot(self, health_data: Dict[str, Any]) -> None:
        """Log system health snapshot."""
        log_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": "system_health_snapshot",
            "overall_status": health_data.get("status"),
            "uptime": health_data.get("uptime"),
            "active_tasks": health_data.get("active_tasks"),
            "critical_alerts": health_data.get("critical_alerts"),
            "agent_count": health_data.get("agent_count"),
            "details": health_data
        }

        self.monitoring_logger.info(json.dumps(log_entry))

    def _extract_violations(self, scan_results: List[Dict[str, Any]]) -> Dict[str, int]:
        """Extract and count violation types from scan results."""
        violations = {}
        for result in scan_results:
            for violation in result.get("violations", []):
                violations[violation] = violations.get(violation, 0) + 1
        return violations

    def generate_daily_summary(self, date: Optional[datetime] = None) -> Dict[str, Any]:
        """Generate a daily summary from log files."""
        if date is None:
            date = datetime.now(UTC).date()

        date_str = date.strftime("%Y-%m-%d")

        summary = {
            "date": date_str,
            "monitoring_events": self._count_events_by_type(self.log_dir / "monitoring.log", date_str),
            "alerts_created": self._count_events_by_type(self.log_dir / "alerts.log", date_str, "created"),
            "alerts_resolved": self._count_events_by_type(self.log_dir / "alerts.log", date_str, "resolved"),
            "compliance_scans": self._count_events_by_type(self.log_dir / "compliance.log", date_str),
            "quality_checks": self._count_events_by_type(self.log_dir / "quality.log", date_str),
            "integration_checks": self._count_events_by_type(self.log_dir / "integration.log", date_str),
            "automation_routines": self._count_events_by_type(self.log_dir / "automation.log", date_str),
        }

        return summary

    def _count_events_by_type(self, log_file: Path, date_str: str, action_filter: Optional[str] = None) -> int:
        """Count events of a specific type for a given date."""
        if not log_file.exists():
            return 0

        count = 0
        try:
            with open(log_file, 'r') as f:
                for line in f:
                    try:
                        log_entry = json.loads(line.strip())
                        if date_str in log_entry.get("timestamp", ""):
                            if action_filter is None or log_entry.get("action") == action_filter:
                                count += 1
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            self.monitoring_logger.error(f"Error reading log file {log_file}: {e}")

        return count

    def get_recent_logs(self, log_type: str, hours: int = 24, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent log entries of a specific type."""
        log_file_map = {
            "monitoring": self.log_dir / "monitoring.log",
            "alerts": self.log_dir / "alerts.log",
            "compliance": self.log_dir / "compliance.log",
            "progress": self.log_dir / "progress.log",
            "quality": self.log_dir / "quality.log",
            "integration": self.log_dir / "integration.log",
            "automation": self.log_dir / "automation.log",
        }

        log_file = log_file_map.get(log_type)
        if not log_file or not log_file.exists():
            return []

        cutoff_time = datetime.now(UTC) - timedelta(hours=hours)
        recent_logs = []

        try:
            with open(log_file, 'r') as f:
                lines = f.readlines()
                # Read from the end to get most recent first
                for line in reversed(lines[-limit*2:]):  # Read more lines to account for filtering
                    try:
                        log_entry = json.loads(line.strip())
                        log_time = datetime.fromisoformat(log_entry.get("timestamp", ""))

                        if log_time >= cutoff_time:
                            recent_logs.append(log_entry)

                        if len(recent_logs) >= limit:
                            break

                    except (json.JSONDecodeError, ValueError):
                        continue
        except Exception as e:
            self.monitoring_logger.error(f"Error reading recent logs from {log_file}: {e}")

        return recent_logs

    def export_logs(self, start_date: datetime, end_date: datetime, log_types: List[str]) -> Dict[str, Any]:
        """Export logs for a date range and specific types."""
        export_data = {
            "export_timestamp": datetime.now(UTC).isoformat(),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "log_types": log_types,
            "logs": {}
        }

        for log_type in log_types:
            logs = self.get_logs_for_period(log_type, start_date, end_date)
            export_data["logs"][log_type] = logs

        return export_data

    def get_logs_for_period(self, log_type: str, start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
        """Get logs for a specific period."""
        log_file_map = {
            "monitoring": self.log_dir / "monitoring.log",
            "alerts": self.log_dir / "alerts.log",
            "compliance": self.log_dir / "compliance.log",
            "progress": self.log_dir / "progress.log",
            "quality": self.log_dir / "quality.log",
            "integration": self.log_dir / "integration.log",
            "automation": self.log_dir / "automation.log",
        }

        log_file = log_file_map.get(log_type)
        if not log_file or not log_file.exists():
            return []

        period_logs = []

        try:
            with open(log_file, 'r') as f:
                for line in f:
                    try:
                        log_entry = json.loads(line.strip())
                        log_time = datetime.fromisoformat(log_entry.get("timestamp", ""))

                        if start_date <= log_time <= end_date:
                            period_logs.append(log_entry)

                    except (json.JSONDecodeError, ValueError):
                        continue
        except Exception as e:
            self.monitoring_logger.error(f"Error reading period logs from {log_file}: {e}")

        return period_logs


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging."""

    def format(self, record: logging.LogRecord) -> str:
        # If the message is already JSON, return it as-is
        try:
            json.loads(record.getMessage())
            return record.getMessage()
        except (json.JSONDecodeError, ValueError):
            # If not JSON, create structured log entry
            log_entry = {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "module": record.module,
                "function": record.funcName,
                "line": record.lineno
            }

            # Add exception info if present
            if record.exc_info:
                log_entry["exception"] = self.formatException(record.exc_info)

            return json.dumps(log_entry)


# Global monitoring logger instance
monitoring_logger = MonitoringLogger()