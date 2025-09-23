"""Audit report generation and export functionality for Nova Forge.

This module provides comprehensive reporting capabilities for audit trails,
including various report formats and automated report generation.
"""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from enum import Enum
from io import StringIO
from typing import Any, Dict, List, Optional, Union

from .audit_logger import AuditEvent, AuditLogger, EventType, EventLevel
from .audit_analyzer import AuditAnalyzer
from .compliance_checker import ComplianceChecker, ComplianceFramework


class ReportType(str, Enum):
    """Types of audit reports."""

    SUMMARY = "summary"
    DETAILED = "detailed"
    SECURITY = "security"
    COMPLIANCE = "compliance"
    USER_ACTIVITY = "user_activity"
    API_USAGE = "api_usage"
    ANOMALIES = "anomalies"
    CUSTOM = "custom"


class ReportFormat(str, Enum):
    """Report output formats."""

    JSON = "json"
    CSV = "csv"
    HTML = "html"
    PDF = "pdf"
    TEXT = "text"


@dataclass
class ReportConfiguration:
    """Configuration for report generation."""

    report_type: ReportType
    format: ReportFormat
    start_time: datetime
    end_time: datetime
    title: str = ""
    include_details: bool = True
    include_compliance: bool = False
    compliance_framework: Optional[ComplianceFramework] = None
    filters: Dict[str, Any] = None
    output_path: Optional[str] = None

    def __post_init__(self):
        if self.filters is None:
            self.filters = {}


class AuditReportGenerator:
    """Comprehensive audit report generator with multiple formats."""

    def __init__(
        self,
        audit_logger: AuditLogger,
        audit_analyzer: Optional[AuditAnalyzer] = None,
        compliance_checker: Optional[ComplianceChecker] = None,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize audit report generator."""
        self._audit_logger = audit_logger
        self._audit_analyzer = audit_analyzer or AuditAnalyzer(audit_logger)
        self._compliance_checker = compliance_checker
        self._logger = logger or logging.getLogger("nova_forge.audit.reports")

    def generate_report(self, config: ReportConfiguration) -> str:
        """Generate an audit report based on configuration."""

        self._logger.info(
            "Generating %s report in %s format for period %s to %s",
            config.report_type.value,
            config.format.value,
            config.start_time.isoformat(),
            config.end_time.isoformat()
        )

        # Gather data based on report type
        report_data = self._gather_report_data(config)

        # Format the report
        formatted_report = self._format_report(report_data, config)

        self._logger.info("Report generation completed successfully")
        return formatted_report

    def generate_summary_report(
        self,
        start_time: datetime,
        end_time: datetime,
        format: ReportFormat = ReportFormat.JSON
    ) -> str:
        """Generate a summary audit report."""

        config = ReportConfiguration(
            report_type=ReportType.SUMMARY,
            format=format,
            start_time=start_time,
            end_time=end_time,
            title=f"Audit Summary Report ({start_time.date()} to {end_time.date()})"
        )

        return self.generate_report(config)

    def generate_security_report(
        self,
        start_time: datetime,
        end_time: datetime,
        format: ReportFormat = ReportFormat.JSON
    ) -> str:
        """Generate a security-focused audit report."""

        config = ReportConfiguration(
            report_type=ReportType.SECURITY,
            format=format,
            start_time=start_time,
            end_time=end_time,
            title=f"Security Audit Report ({start_time.date()} to {end_time.date()})",
            filters={"event_types": ["auth_failed", "access_denied", "security_violation"]}
        )

        return self.generate_report(config)

    def generate_compliance_report(
        self,
        framework: ComplianceFramework,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        format: ReportFormat = ReportFormat.JSON
    ) -> str:
        """Generate a compliance report for a specific framework."""

        if not start_time:
            start_time = datetime.now(timezone.utc) - timedelta(days=30)
        if not end_time:
            end_time = datetime.now(timezone.utc)

        config = ReportConfiguration(
            report_type=ReportType.COMPLIANCE,
            format=format,
            start_time=start_time,
            end_time=end_time,
            title=f"{framework.value.upper()} Compliance Report",
            include_compliance=True,
            compliance_framework=framework
        )

        return self.generate_report(config)

    def generate_user_activity_report(
        self,
        user_id: str,
        start_time: datetime,
        end_time: datetime,
        format: ReportFormat = ReportFormat.JSON
    ) -> str:
        """Generate a user activity report."""

        config = ReportConfiguration(
            report_type=ReportType.USER_ACTIVITY,
            format=format,
            start_time=start_time,
            end_time=end_time,
            title=f"User Activity Report for {user_id}",
            filters={"user_id": user_id}
        )

        return self.generate_report(config)

    def _gather_report_data(self, config: ReportConfiguration) -> Dict[str, Any]:
        """Gather data for the report based on configuration."""

        data = {
            "metadata": {
                "report_type": config.report_type.value,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "period": {
                    "start": config.start_time.isoformat(),
                    "end": config.end_time.isoformat(),
                    "duration_hours": (config.end_time - config.start_time).total_seconds() / 3600
                },
                "title": config.title or f"{config.report_type.value.title()} Report"
            }
        }

        # Get events based on filters
        events = self._get_filtered_events(config)
        data["events_summary"] = {
            "total_events": len(events),
            "period_coverage": "complete" if events else "no_data"
        }

        if config.report_type == ReportType.SUMMARY:
            data.update(self._gather_summary_data(events, config))
        elif config.report_type == ReportType.SECURITY:
            data.update(self._gather_security_data(events, config))
        elif config.report_type == ReportType.COMPLIANCE:
            data.update(self._gather_compliance_data(config))
        elif config.report_type == ReportType.USER_ACTIVITY:
            data.update(self._gather_user_activity_data(events, config))
        elif config.report_type == ReportType.API_USAGE:
            data.update(self._gather_api_usage_data(events, config))
        elif config.report_type == ReportType.DETAILED:
            data.update(self._gather_detailed_data(events, config))
        elif config.report_type == ReportType.ANOMALIES:
            data.update(self._gather_anomalies_data(events, config))

        return data

    def _get_filtered_events(self, config: ReportConfiguration) -> List[AuditEvent]:
        """Get audit events based on report configuration filters."""

        # Start with time-based query
        events = self._audit_logger.query_events(
            start_time=config.start_time,
            end_time=config.end_time,
            limit=50000  # Adjust based on needs
        )

        # Apply additional filters
        if config.filters:
            if "user_id" in config.filters:
                events = [e for e in events if e.user_id == config.filters["user_id"]]

            if "event_types" in config.filters:
                allowed_types = config.filters["event_types"]
                events = [e for e in events if e.event_type.value in allowed_types]

            if "outcome" in config.filters:
                events = [e for e in events if e.outcome == config.filters["outcome"]]

            if "security_only" in config.filters and config.filters["security_only"]:
                events = [e for e in events if "security" in e.security_labels]

        return events

    def _gather_summary_data(self, events: List[AuditEvent], config: ReportConfiguration) -> Dict[str, Any]:
        """Gather summary report data."""

        analysis = self._audit_analyzer.analyze_time_period(
            config.start_time,
            config.end_time,
            include_anomalies=True
        )

        return {
            "summary": analysis["summary"],
            "patterns": analysis.get("patterns", []),
            "user_activity": analysis.get("user_activity", {}),
            "security_events": analysis.get("security_events", {}),
            "api_usage": analysis.get("api_usage", {}),
            "anomalies": analysis.get("anomalies", [])
        }

    def _gather_security_data(self, events: List[AuditEvent], config: ReportConfiguration) -> Dict[str, Any]:
        """Gather security-focused report data."""

        security_events = [
            e for e in events
            if "security" in e.security_labels or e.event_type in [
                EventType.AUTH_FAILED,
                EventType.ACCESS_DENIED,
                EventType.SECURITY_VIOLATION,
                EventType.SUSPICIOUS_ACTIVITY
            ]
        ]

        # Analyze security events
        failed_logins = [e for e in security_events if e.event_type == EventType.AUTH_FAILED]
        access_denied = [e for e in security_events if e.event_type == EventType.ACCESS_DENIED]

        # Group by user and IP
        failed_by_user = {}
        failed_by_ip = {}
        for event in failed_logins:
            if event.user_id:
                failed_by_user[event.user_id] = failed_by_user.get(event.user_id, 0) + 1
            if event.source_ip:
                failed_by_ip[event.source_ip] = failed_by_ip.get(event.source_ip, 0) + 1

        return {
            "security_summary": {
                "total_security_events": len(security_events),
                "failed_logins": len(failed_logins),
                "access_denied": len(access_denied),
                "unique_users_with_failures": len(failed_by_user),
                "unique_ips_with_failures": len(failed_by_ip)
            },
            "top_failed_users": sorted(failed_by_user.items(), key=lambda x: x[1], reverse=True)[:10],
            "top_failed_ips": sorted(failed_by_ip.items(), key=lambda x: x[1], reverse=True)[:10],
            "security_events": [self._serialize_event(e) for e in security_events[:100]] if config.include_details else []
        }

    def _gather_compliance_data(self, config: ReportConfiguration) -> Dict[str, Any]:
        """Gather compliance report data."""

        if not self._compliance_checker:
            return {"compliance": {"error": "Compliance checker not available"}}

        results = self._compliance_checker.check_compliance(
            framework=config.compliance_framework,
            start_time=config.start_time,
            end_time=config.end_time
        )

        compliance_report = self._compliance_checker.generate_compliance_report(
            framework=config.compliance_framework
        )

        return {
            "compliance": compliance_report,
            "detailed_results": [asdict(result) for result in results.values()] if config.include_details else []
        }

    def _gather_user_activity_data(self, events: List[AuditEvent], config: ReportConfiguration) -> Dict[str, Any]:
        """Gather user activity report data."""

        user_id = config.filters.get("user_id")
        user_events = [e for e in events if e.user_id == user_id] if user_id else events

        # Analyze user activity patterns
        login_events = [e for e in user_events if e.event_type == EventType.USER_LOGIN]
        api_events = [e for e in user_events if e.event_type == EventType.API_REQUEST]
        admin_events = [e for e in user_events if e.event_type in [
            EventType.USER_CREATED,
            EventType.USER_MODIFIED,
            EventType.PERMISSION_GRANTED
        ]]

        # Activity timeline by hour
        activity_by_hour = {}
        for event in user_events:
            hour = event.timestamp.hour
            activity_by_hour[hour] = activity_by_hour.get(hour, 0) + 1

        return {
            "user_activity": {
                "user_id": user_id,
                "total_events": len(user_events),
                "login_count": len(login_events),
                "api_requests": len(api_events),
                "admin_actions": len(admin_events),
                "activity_by_hour": activity_by_hour,
                "first_activity": min(e.timestamp for e in user_events).isoformat() if user_events else None,
                "last_activity": max(e.timestamp for e in user_events).isoformat() if user_events else None
            },
            "events": [self._serialize_event(e) for e in user_events[:500]] if config.include_details else []
        }

    def _gather_api_usage_data(self, events: List[AuditEvent], config: ReportConfiguration) -> Dict[str, Any]:
        """Gather API usage report data."""

        api_events = [e for e in events if e.event_type == EventType.API_REQUEST]

        # Analyze API patterns
        endpoints = {}
        methods = {}
        status_codes = {}
        users = {}

        for event in api_events:
            if event.details:
                endpoint = event.details.get("path", "unknown")
                method = event.details.get("method", "unknown")
                status = event.details.get("status_code", 0)

                endpoints[endpoint] = endpoints.get(endpoint, 0) + 1
                methods[method] = methods.get(method, 0) + 1
                status_codes[status] = status_codes.get(status, 0) + 1

            if event.user_id:
                users[event.user_id] = users.get(event.user_id, 0) + 1

        return {
            "api_usage": {
                "total_requests": len(api_events),
                "unique_endpoints": len(endpoints),
                "unique_users": len(users),
                "top_endpoints": sorted(endpoints.items(), key=lambda x: x[1], reverse=True)[:20],
                "methods": dict(sorted(methods.items(), key=lambda x: x[1], reverse=True)),
                "status_codes": dict(sorted(status_codes.items(), key=lambda x: x[1], reverse=True)),
                "top_users": sorted(users.items(), key=lambda x: x[1], reverse=True)[:10]
            }
        }

    def _gather_detailed_data(self, events: List[AuditEvent], config: ReportConfiguration) -> Dict[str, Any]:
        """Gather detailed report data."""

        return {
            "events": [self._serialize_event(e) for e in events],
            "statistics": {
                "total_events": len(events),
                "event_types": {et.value: len([e for e in events if e.event_type == et]) for et in EventType},
                "levels": {level.value: len([e for e in events if e.level == level]) for level in EventLevel}
            }
        }

    def _gather_anomalies_data(self, events: List[AuditEvent], config: ReportConfiguration) -> Dict[str, Any]:
        """Gather anomalies report data."""

        analysis = self._audit_analyzer.analyze_time_period(
            config.start_time,
            config.end_time,
            include_anomalies=True
        )

        return {
            "anomalies": analysis.get("anomalies", []),
            "anomaly_summary": {
                "total_anomalies": len(analysis.get("anomalies", [])),
                "high_severity": len([a for a in analysis.get("anomalies", []) if a.get("severity") == "high"]),
                "critical_severity": len([a for a in analysis.get("anomalies", []) if a.get("severity") == "critical"])
            }
        }

    def _format_report(self, data: Dict[str, Any], config: ReportConfiguration) -> str:
        """Format report data according to the specified format."""

        if config.format == ReportFormat.JSON:
            return json.dumps(data, indent=2, default=str)
        elif config.format == ReportFormat.CSV:
            return self._format_as_csv(data, config)
        elif config.format == ReportFormat.TEXT:
            return self._format_as_text(data, config)
        elif config.format == ReportFormat.HTML:
            return self._format_as_html(data, config)
        else:
            raise ValueError(f"Unsupported report format: {config.format}")

    def _format_as_csv(self, data: Dict[str, Any], config: ReportConfiguration) -> str:
        """Format report data as CSV."""

        output = StringIO()
        writer = csv.writer(output)

        # Write metadata
        writer.writerow(["Report Metadata"])
        writer.writerow(["Title", data["metadata"]["title"]])
        writer.writerow(["Generated At", data["metadata"]["generated_at"]])
        writer.writerow(["Period Start", data["metadata"]["period"]["start"]])
        writer.writerow(["Period End", data["metadata"]["period"]["end"]])
        writer.writerow([])

        # Write events if available
        if "events" in data and data["events"]:
            writer.writerow(["Event Details"])
            writer.writerow([
                "Event ID", "Timestamp", "Type", "Level", "User ID",
                "Source IP", "Message", "Outcome"
            ])

            for event in data["events"]:
                writer.writerow([
                    event.get("event_id", ""),
                    event.get("timestamp", ""),
                    event.get("event_type", ""),
                    event.get("level", ""),
                    event.get("user_id", ""),
                    event.get("source_ip", ""),
                    event.get("message", ""),
                    event.get("outcome", "")
                ])

        return output.getvalue()

    def _format_as_text(self, data: Dict[str, Any], config: ReportConfiguration) -> str:
        """Format report data as plain text."""

        lines = []
        lines.append("=" * 60)
        lines.append(data["metadata"]["title"])
        lines.append("=" * 60)
        lines.append(f"Generated: {data['metadata']['generated_at']}")
        lines.append(f"Period: {data['metadata']['period']['start']} to {data['metadata']['period']['end']}")
        lines.append("")

        # Add summary if available
        if "summary" in data:
            lines.append("SUMMARY")
            lines.append("-" * 30)
            summary = data["summary"]
            lines.append(f"Total Events: {summary.get('total_events', 0)}")
            lines.append(f"Unique Users: {summary.get('unique_users', 0)}")
            lines.append("")

        # Add security data if available
        if "security_summary" in data:
            lines.append("SECURITY SUMMARY")
            lines.append("-" * 30)
            sec = data["security_summary"]
            lines.append(f"Security Events: {sec.get('total_security_events', 0)}")
            lines.append(f"Failed Logins: {sec.get('failed_logins', 0)}")
            lines.append(f"Access Denied: {sec.get('access_denied', 0)}")
            lines.append("")

        # Add compliance data if available
        if "compliance" in data and isinstance(data["compliance"], dict):
            lines.append("COMPLIANCE SUMMARY")
            lines.append("-" * 30)
            comp = data["compliance"]
            if "summary" in comp:
                summary = comp["summary"]
                lines.append(f"Total Rules: {summary.get('total_rules', 0)}")
                lines.append(f"Compliant: {summary.get('compliant', 0)}")
                lines.append(f"Non-Compliant: {summary.get('non_compliant', 0)}")
                lines.append(f"Compliance %: {summary.get('compliance_percentage', 0):.1f}%")
                lines.append("")

        return "\n".join(lines)

    def _format_as_html(self, data: Dict[str, Any], config: ReportConfiguration) -> str:
        """Format report data as HTML."""

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>{data['metadata']['title']}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background-color: #f0f0f0; padding: 10px; border-radius: 5px; }}
                .section {{ margin: 20px 0; }}
                .summary-table {{ border-collapse: collapse; width: 100%; }}
                .summary-table th, .summary-table td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                .summary-table th {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>{data['metadata']['title']}</h1>
                <p>Generated: {data['metadata']['generated_at']}</p>
                <p>Period: {data['metadata']['period']['start']} to {data['metadata']['period']['end']}</p>
            </div>
        """

        # Add summary section
        if "summary" in data:
            html += """
            <div class="section">
                <h2>Summary</h2>
                <table class="summary-table">
            """
            summary = data["summary"]
            for key, value in summary.items():
                if isinstance(value, (int, float, str)):
                    html += f"<tr><td>{key.replace('_', ' ').title()}</td><td>{value}</td></tr>"

            html += "</table></div>"

        html += "</body></html>"
        return html

    def _serialize_event(self, event: AuditEvent) -> Dict[str, Any]:
        """Serialize an audit event for report inclusion."""
        return {
            "event_id": event.event_id,
            "timestamp": event.timestamp.isoformat(),
            "event_type": event.event_type.value,
            "level": event.level.value,
            "user_id": event.user_id,
            "source_ip": event.source_ip,
            "message": event.message,
            "outcome": event.outcome,
            "resource": event.resource,
            "action": event.action,
            "details": event.details
        }


__all__ = [
    "AuditReportGenerator",
    "ReportType",
    "ReportFormat",
    "ReportConfiguration"
]