"""
Security Metrics and Issue Tracking System for Nova Forge

This module provides comprehensive security metrics collection, tracking,
and reporting capabilities with integration to existing audit systems.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict, field
from enum import Enum
import hashlib
from pathlib import Path

# Import Nova Forge components
from backend.forge_orchestrator.audit.audit_logger import AuditLogger, EventType, EventLevel
from backend.forge_orchestrator.cache.redis_client import RedisManager


class SecurityMetricType(str, Enum):
    """Types of security metrics."""
    VULNERABILITY_COUNT = "vulnerability_count"
    SECURITY_HOTSPOT_COUNT = "security_hotspot_count"
    CODE_COVERAGE = "code_coverage"
    DEPENDENCY_RISK = "dependency_risk"
    COMPLIANCE_SCORE = "compliance_score"
    SECURITY_DEBT = "security_debt"
    SCAN_FREQUENCY = "scan_frequency"
    REMEDIATION_TIME = "remediation_time"
    FALSE_POSITIVE_RATE = "false_positive_rate"


class SeverityLevel(str, Enum):
    """Security issue severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class IssueStatus(str, Enum):
    """Security issue status."""
    OPEN = "open"
    CONFIRMED = "confirmed"
    FALSE_POSITIVE = "false_positive"
    WONT_FIX = "wont_fix"
    RESOLVED = "resolved"
    REOPENED = "reopened"


@dataclass
class SecurityIssue:
    """Represents a security issue with tracking metadata."""
    id: str
    title: str
    description: str
    severity: SeverityLevel
    type: str  # vulnerability, security_hotspot, code_smell, etc.
    status: IssueStatus = IssueStatus.OPEN

    # Location information
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    component: Optional[str] = None

    # Metadata
    cwe_id: Optional[str] = None
    cvss_score: Optional[float] = None
    rule_id: Optional[str] = None
    tool_source: Optional[str] = None

    # Tracking information
    created_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    assigned_to: Optional[str] = None
    reporter: Optional[str] = None

    # Resolution tracking
    resolution_date: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    remediation_effort: Optional[str] = None  # minutes, hours, days

    # Compliance and tags
    compliance_frameworks: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)

    # Business impact
    business_impact: Optional[str] = None
    exploitability: Optional[str] = None

    def __post_init__(self):
        """Post-initialization processing."""
        if not self.id:
            # Generate ID from content hash
            content = f"{self.title}{self.file_path}{self.line_number}{self.rule_id}"
            self.id = hashlib.sha256(content.encode()).hexdigest()[:16]


@dataclass
class SecurityMetric:
    """Represents a security metric measurement."""
    metric_type: SecurityMetricType
    value: Union[int, float, str]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    project_id: Optional[str] = None
    scan_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SecurityReport:
    """Comprehensive security report."""
    report_id: str
    project_id: str
    scan_timestamp: datetime

    # Issue counts by severity
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    info_count: int = 0

    # Issue counts by type
    vulnerability_count: int = 0
    security_hotspot_count: int = 0
    code_smell_count: int = 0

    # Quality metrics
    code_coverage: Optional[float] = None
    security_rating: Optional[str] = None
    maintainability_rating: Optional[str] = None
    reliability_rating: Optional[str] = None

    # Compliance scores
    compliance_scores: Dict[str, float] = field(default_factory=dict)

    # Trend analysis
    trend_data: Dict[str, List[float]] = field(default_factory=dict)

    # Summary
    total_issues: int = 0
    resolved_issues: int = 0
    new_issues: int = 0

    def __post_init__(self):
        """Calculate derived metrics."""
        self.total_issues = (
            self.critical_count + self.high_count + self.medium_count +
            self.low_count + self.info_count
        )


class SecurityMetricsCollector:
    """
    Comprehensive security metrics collection and tracking system.

    Integrates with Nova Forge audit system and provides real-time
    security metrics, issue tracking, and compliance reporting.
    """

    def __init__(
        self,
        redis_manager: Optional[RedisManager] = None,
        audit_logger: Optional[AuditLogger] = None
    ):
        """Initialize security metrics collector."""
        self.redis_manager = redis_manager
        self.audit_logger = audit_logger
        self.logger = logging.getLogger(__name__)

        # Redis keys
        self.issues_key = "security:issues"
        self.metrics_key = "security:metrics"
        self.reports_key = "security:reports"
        self.projects_key = "security:projects"

        # Metric retention (days)
        self.metric_retention_days = 90
        self.issue_retention_days = 365

    async def record_security_issue(
        self,
        issue: SecurityIssue,
        project_id: str,
        scan_id: Optional[str] = None
    ) -> bool:
        """Record a new security issue."""
        try:
            # Add project and scan context
            issue_data = asdict(issue)
            issue_data["project_id"] = project_id
            issue_data["scan_id"] = scan_id
            issue_data["created_date"] = issue.created_date.isoformat()
            issue_data["updated_date"] = issue.updated_date.isoformat()

            if issue.resolution_date:
                issue_data["resolution_date"] = issue.resolution_date.isoformat()

            # Store in Redis if available
            if self.redis_manager:
                client = self.redis_manager.get_client()
                issue_key = f"{self.issues_key}:{project_id}:{issue.id}"

                # Store issue data
                await self._store_json_data(client, issue_key, issue_data)

                # Add to project issues index
                project_issues_key = f"{self.issues_key}:index:{project_id}"
                client.sadd(project_issues_key, issue.id)

                # Set expiration
                expiry_seconds = self.issue_retention_days * 24 * 60 * 60
                client.expire(issue_key, expiry_seconds)
                client.expire(project_issues_key, expiry_seconds)

            # Log to audit system
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.SECURITY_VIOLATION,
                    message=f"Security issue recorded: {issue.title}",
                    level=self._map_severity_to_event_level(issue.severity),
                    details={
                        "issue_id": issue.id,
                        "severity": issue.severity.value,
                        "type": issue.type,
                        "file_path": issue.file_path,
                        "cwe_id": issue.cwe_id,
                        "tool_source": issue.tool_source
                    },
                    security_labels=["vulnerability_detection"],
                    compliance_tags=issue.compliance_frameworks
                )

            self.logger.info(f"Recorded security issue: {issue.id} ({issue.severity.value})")
            return True

        except Exception as e:
            self.logger.error(f"Failed to record security issue: {e}")
            return False

    async def update_issue_status(
        self,
        issue_id: str,
        project_id: str,
        new_status: IssueStatus,
        resolution_notes: Optional[str] = None,
        assigned_to: Optional[str] = None
    ) -> bool:
        """Update security issue status."""
        try:
            if not self.redis_manager:
                return False

            client = self.redis_manager.get_client()
            issue_key = f"{self.issues_key}:{project_id}:{issue_id}"

            # Get existing issue
            issue_data = await self._get_json_data(client, issue_key)
            if not issue_data:
                self.logger.warning(f"Issue not found: {issue_id}")
                return False

            # Update status and metadata
            old_status = issue_data.get("status")
            issue_data["status"] = new_status.value
            issue_data["updated_date"] = datetime.now(timezone.utc).isoformat()

            if resolution_notes:
                issue_data["resolution_notes"] = resolution_notes

            if assigned_to:
                issue_data["assigned_to"] = assigned_to

            if new_status == IssueStatus.RESOLVED:
                issue_data["resolution_date"] = datetime.now(timezone.utc).isoformat()

            # Store updated issue
            await self._store_json_data(client, issue_key, issue_data)

            # Log status change
            if self.audit_logger:
                self.audit_logger.log_event(
                    event_type=EventType.DATA_WRITE,
                    message=f"Security issue status updated: {issue_id}",
                    details={
                        "issue_id": issue_id,
                        "old_status": old_status,
                        "new_status": new_status.value,
                        "assigned_to": assigned_to
                    },
                    security_labels=["issue_management"],
                    compliance_tags=["change_tracking"]
                )

            return True

        except Exception as e:
            self.logger.error(f"Failed to update issue status: {e}")
            return False

    async def record_metric(
        self,
        metric: SecurityMetric,
        project_id: Optional[str] = None
    ) -> bool:
        """Record a security metric."""
        try:
            metric_data = asdict(metric)
            metric_data["timestamp"] = metric.timestamp.isoformat()

            if project_id:
                metric_data["project_id"] = project_id

            # Store in Redis if available
            if self.redis_manager:
                client = self.redis_manager.get_client()

                # Create timestamped key
                timestamp_key = int(metric.timestamp.timestamp())
                metric_key = f"{self.metrics_key}:{metric.metric_type.value}:{timestamp_key}"

                # Store metric data
                await self._store_json_data(client, metric_key, metric_data)

                # Add to metrics index
                metrics_index_key = f"{self.metrics_key}:index:{metric.metric_type.value}"
                client.zadd(metrics_index_key, {metric_key: timestamp_key})

                # Set expiration
                expiry_seconds = self.metric_retention_days * 24 * 60 * 60
                client.expire(metric_key, expiry_seconds)
                client.expire(metrics_index_key, expiry_seconds)

            self.logger.debug(f"Recorded metric: {metric.metric_type.value} = {metric.value}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to record metric: {e}")
            return False

    async def get_project_issues(
        self,
        project_id: str,
        status_filter: Optional[List[IssueStatus]] = None,
        severity_filter: Optional[List[SeverityLevel]] = None,
        limit: int = 100
    ) -> List[SecurityIssue]:
        """Get security issues for a project."""
        issues = []

        try:
            if not self.redis_manager:
                return issues

            client = self.redis_manager.get_client()
            project_issues_key = f"{self.issues_key}:index:{project_id}"

            # Get issue IDs
            issue_ids = client.smembers(project_issues_key)

            for issue_id in list(issue_ids)[:limit]:
                issue_key = f"{self.issues_key}:{project_id}:{issue_id.decode()}"
                issue_data = await self._get_json_data(client, issue_key)

                if not issue_data:
                    continue

                # Apply filters
                if status_filter:
                    if IssueStatus(issue_data.get("status", "open")) not in status_filter:
                        continue

                if severity_filter:
                    if SeverityLevel(issue_data.get("severity", "medium")) not in severity_filter:
                        continue

                # Convert to SecurityIssue object
                issue = self._dict_to_security_issue(issue_data)
                issues.append(issue)

        except Exception as e:
            self.logger.error(f"Failed to get project issues: {e}")

        return issues

    async def get_security_metrics(
        self,
        metric_type: SecurityMetricType,
        project_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100
    ) -> List[SecurityMetric]:
        """Get security metrics for analysis."""
        metrics = []

        try:
            if not self.redis_manager:
                return metrics

            client = self.redis_manager.get_client()
            metrics_index_key = f"{self.metrics_key}:index:{metric_type.value}"

            # Calculate time range
            if not start_time:
                start_time = datetime.now(timezone.utc) - timedelta(days=30)
            if not end_time:
                end_time = datetime.now(timezone.utc)

            start_ts = int(start_time.timestamp())
            end_ts = int(end_time.timestamp())

            # Get metric keys in time range
            metric_keys = client.zrangebyscore(
                metrics_index_key, start_ts, end_ts, withscores=False
            )

            for metric_key in list(metric_keys)[:limit]:
                metric_data = await self._get_json_data(client, metric_key.decode())

                if not metric_data:
                    continue

                # Filter by project if specified
                if project_id and metric_data.get("project_id") != project_id:
                    continue

                # Convert to SecurityMetric object
                metric = self._dict_to_security_metric(metric_data)
                metrics.append(metric)

        except Exception as e:
            self.logger.error(f"Failed to get security metrics: {e}")

        return metrics

    async def generate_security_report(
        self,
        project_id: str,
        scan_id: Optional[str] = None
    ) -> SecurityReport:
        """Generate comprehensive security report."""
        report_id = f"report_{project_id}_{int(datetime.now().timestamp())}"

        # Get all project issues
        issues = await self.get_project_issues(project_id)

        # Initialize report
        report = SecurityReport(
            report_id=report_id,
            project_id=project_id,
            scan_timestamp=datetime.now(timezone.utc)
        )

        # Count issues by severity
        for issue in issues:
            if issue.status not in [IssueStatus.RESOLVED, IssueStatus.FALSE_POSITIVE]:
                if issue.severity == SeverityLevel.CRITICAL:
                    report.critical_count += 1
                elif issue.severity == SeverityLevel.HIGH:
                    report.high_count += 1
                elif issue.severity == SeverityLevel.MEDIUM:
                    report.medium_count += 1
                elif issue.severity == SeverityLevel.LOW:
                    report.low_count += 1
                elif issue.severity == SeverityLevel.INFO:
                    report.info_count += 1

        # Count issues by type
        for issue in issues:
            if issue.status not in [IssueStatus.RESOLVED, IssueStatus.FALSE_POSITIVE]:
                if "vulnerability" in issue.type.lower():
                    report.vulnerability_count += 1
                elif "hotspot" in issue.type.lower():
                    report.security_hotspot_count += 1
                elif "smell" in issue.type.lower():
                    report.code_smell_count += 1

        # Calculate resolution metrics
        resolved_issues = [i for i in issues if i.status == IssueStatus.RESOLVED]
        report.resolved_issues = len(resolved_issues)

        # Get recent metrics for trends
        await self._add_trend_data(report, project_id)

        # Store report
        await self._store_report(report)

        return report

    async def _add_trend_data(self, report: SecurityReport, project_id: str):
        """Add trend analysis data to report."""
        try:
            # Get metrics for the last 30 days
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(days=30)

            # Vulnerability count trend
            vuln_metrics = await self.get_security_metrics(
                SecurityMetricType.VULNERABILITY_COUNT,
                project_id=project_id,
                start_time=start_time,
                end_time=end_time
            )

            report.trend_data["vulnerability_count"] = [
                float(m.value) for m in vuln_metrics
            ]

            # Security hotspot trend
            hotspot_metrics = await self.get_security_metrics(
                SecurityMetricType.SECURITY_HOTSPOT_COUNT,
                project_id=project_id,
                start_time=start_time,
                end_time=end_time
            )

            report.trend_data["security_hotspot_count"] = [
                float(m.value) for m in hotspot_metrics
            ]

            # Code coverage trend
            coverage_metrics = await self.get_security_metrics(
                SecurityMetricType.CODE_COVERAGE,
                project_id=project_id,
                start_time=start_time,
                end_time=end_time
            )

            report.trend_data["code_coverage"] = [
                float(m.value) for m in coverage_metrics
            ]

        except Exception as e:
            self.logger.warning(f"Failed to add trend data: {e}")

    async def _store_report(self, report: SecurityReport):
        """Store security report."""
        try:
            if not self.redis_manager:
                return

            client = self.redis_manager.get_client()
            report_key = f"{self.reports_key}:{report.project_id}:{report.report_id}"

            # Convert report to dict
            report_data = asdict(report)
            report_data["scan_timestamp"] = report.scan_timestamp.isoformat()

            # Store report
            await self._store_json_data(client, report_key, report_data)

            # Add to reports index
            reports_index_key = f"{self.reports_key}:index:{report.project_id}"
            timestamp = int(report.scan_timestamp.timestamp())
            client.zadd(reports_index_key, {report_key: timestamp})

            # Set expiration (keep reports longer)
            expiry_seconds = 180 * 24 * 60 * 60  # 6 months
            client.expire(report_key, expiry_seconds)

        except Exception as e:
            self.logger.error(f"Failed to store report: {e}")

    def _map_severity_to_event_level(self, severity: SeverityLevel) -> EventLevel:
        """Map security severity to audit event level."""
        mapping = {
            SeverityLevel.CRITICAL: EventLevel.CRITICAL,
            SeverityLevel.HIGH: EventLevel.ERROR,
            SeverityLevel.MEDIUM: EventLevel.WARNING,
            SeverityLevel.LOW: EventLevel.INFO,
            SeverityLevel.INFO: EventLevel.DEBUG
        }
        return mapping.get(severity, EventLevel.INFO)

    def _dict_to_security_issue(self, data: Dict[str, Any]) -> SecurityIssue:
        """Convert dictionary to SecurityIssue object."""
        # Handle datetime fields
        for date_field in ["created_date", "updated_date", "resolution_date"]:
            if data.get(date_field):
                data[date_field] = datetime.fromisoformat(data[date_field])

        # Handle enums
        data["severity"] = SeverityLevel(data.get("severity", "medium"))
        data["status"] = IssueStatus(data.get("status", "open"))

        return SecurityIssue(**data)

    def _dict_to_security_metric(self, data: Dict[str, Any]) -> SecurityMetric:
        """Convert dictionary to SecurityMetric object."""
        # Handle datetime field
        if data.get("timestamp"):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])

        # Handle enum
        data["metric_type"] = SecurityMetricType(data["metric_type"])

        return SecurityMetric(**data)

    async def _store_json_data(self, client, key: str, data: Dict[str, Any]):
        """Store JSON data in Redis."""
        json_data = json.dumps(data, default=str)
        client.set(key, json_data)

    async def _get_json_data(self, client, key: str) -> Optional[Dict[str, Any]]:
        """Get JSON data from Redis."""
        try:
            data = client.get(key)
            if data:
                if isinstance(data, bytes):
                    data = data.decode('utf-8')
                return json.loads(data)
        except Exception as e:
            self.logger.debug(f"Failed to get JSON data for key {key}: {e}")
        return None

    async def get_compliance_score(
        self,
        project_id: str,
        framework: str
    ) -> float:
        """Calculate compliance score for a specific framework."""
        try:
            # Get all project issues
            issues = await self.get_project_issues(project_id)

            # Filter issues relevant to the framework
            framework_issues = [
                issue for issue in issues
                if framework.lower() in [tag.lower() for tag in issue.compliance_frameworks]
                and issue.status not in [IssueStatus.RESOLVED, IssueStatus.FALSE_POSITIVE]
            ]

            if not framework_issues:
                return 100.0  # Perfect score if no relevant issues

            # Calculate weighted score based on severity
            total_weight = 0
            severity_weights = {
                SeverityLevel.CRITICAL: 10,
                SeverityLevel.HIGH: 7,
                SeverityLevel.MEDIUM: 4,
                SeverityLevel.LOW: 2,
                SeverityLevel.INFO: 1
            }

            for issue in framework_issues:
                total_weight += severity_weights.get(issue.severity, 1)

            # Normalize to 0-100 scale (lower weight = higher score)
            max_possible_weight = len(framework_issues) * 10  # All critical
            score = max(0, 100 - (total_weight / max_possible_weight * 100))

            return round(score, 2)

        except Exception as e:
            self.logger.error(f"Failed to calculate compliance score: {e}")
            return 0.0

    async def get_security_dashboard_data(self, project_id: str) -> Dict[str, Any]:
        """Get comprehensive security dashboard data."""
        try:
            # Get current issues
            issues = await self.get_project_issues(project_id)

            # Calculate issue counts
            open_issues = [i for i in issues if i.status == IssueStatus.OPEN]
            critical_issues = [i for i in open_issues if i.severity == SeverityLevel.CRITICAL]
            high_issues = [i for i in open_issues if i.severity == SeverityLevel.HIGH]

            # Get recent metrics
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(days=7)

            recent_vuln_metrics = await self.get_security_metrics(
                SecurityMetricType.VULNERABILITY_COUNT,
                project_id=project_id,
                start_time=start_time,
                end_time=end_time
            )

            # Calculate compliance scores
            compliance_scores = {}
            frameworks = ["SOX", "GDPR", "HIPAA", "PCI_DSS", "ISO_27001"]
            for framework in frameworks:
                compliance_scores[framework] = await self.get_compliance_score(
                    project_id, framework
                )

            return {
                "project_id": project_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "issue_summary": {
                    "total_open": len(open_issues),
                    "critical": len(critical_issues),
                    "high": len(high_issues),
                    "total_resolved": len([i for i in issues if i.status == IssueStatus.RESOLVED])
                },
                "compliance_scores": compliance_scores,
                "recent_trends": {
                    "vulnerability_count": [float(m.value) for m in recent_vuln_metrics[-10:]]
                },
                "top_issues": [
                    {
                        "id": issue.id,
                        "title": issue.title,
                        "severity": issue.severity.value,
                        "type": issue.type,
                        "file_path": issue.file_path
                    }
                    for issue in sorted(
                        critical_issues + high_issues,
                        key=lambda x: (x.severity.value, x.created_date),
                        reverse=True
                    )[:10]
                ]
            }

        except Exception as e:
            self.logger.error(f"Failed to get dashboard data: {e}")
            return {}


# Example usage and testing
async def main():
    """Example usage of SecurityMetricsCollector."""
    # Initialize components (in real usage, these would be injected)
    redis_manager = None  # RedisManager()
    audit_logger = None   # AuditLogger()

    collector = SecurityMetricsCollector(
        redis_manager=redis_manager,
        audit_logger=audit_logger
    )

    # Example: Record a security issue
    issue = SecurityIssue(
        id="",  # Will be auto-generated
        title="SQL Injection Vulnerability",
        description="Potential SQL injection in user input handling",
        severity=SeverityLevel.HIGH,
        type="vulnerability",
        file_path="src/api/users.py",
        line_number=45,
        cwe_id="CWE-89",
        tool_source="bandit",
        compliance_frameworks=["SOX", "PCI_DSS"]
    )

    await collector.record_security_issue(issue, "nova-forge-project")

    # Example: Record a metric
    metric = SecurityMetric(
        metric_type=SecurityMetricType.VULNERABILITY_COUNT,
        value=5,
        project_id="nova-forge-project"
    )

    await collector.record_metric(metric)

    # Example: Generate report
    report = await collector.generate_security_report("nova-forge-project")
    print(f"Generated report: {report.report_id}")
    print(f"Total issues: {report.total_issues}")
    print(f"Critical: {report.critical_count}, High: {report.high_count}")


if __name__ == "__main__":
    asyncio.run(main())