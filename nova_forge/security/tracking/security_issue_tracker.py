"""
Enterprise Security Issue Tracking and Metrics Collection for Nova Forge
Comprehensive security vulnerability management, metrics aggregation, and reporting system
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid
import hashlib
from collections import defaultdict, deque
import sqlite3
import aiofiles
import pandas as pd
import numpy as np


class IssueStatus(str, Enum):
    """Security issue status enumeration."""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REJECTED = "rejected"
    DEFERRED = "deferred"


class IssuePriority(str, Enum):
    """Security issue priority enumeration."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class IssueCategory(str, Enum):
    """Security issue category enumeration."""
    VULNERABILITY = "vulnerability"
    MISCONFIGURATION = "misconfiguration"
    SECRET_EXPOSURE = "secret_exposure"
    COMPLIANCE_VIOLATION = "compliance_violation"
    POLICY_VIOLATION = "policy_violation"
    THREAT_DETECTION = "threat_detection"


@dataclass
class SecurityIssue:
    """Comprehensive security issue representation."""
    # Core identification
    issue_id: str
    title: str
    description: str
    category: IssueCategory
    priority: IssuePriority
    status: IssueStatus

    # Classification
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    confidence: float  # 0.0 to 1.0

    # Source information
    source_scanner: str  # trivy, zap, sonarqube, bandit, etc.
    source_scan_id: str
    discovery_timestamp: datetime

    # Location and context
    affected_components: List[str] = field(default_factory=list)
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    code_snippet: Optional[str] = None

    # Vulnerability details (if applicable)
    cve_id: Optional[str] = None
    cwe_ids: List[str] = field(default_factory=list)
    cvss_score: Optional[float] = None
    cvss_vector: Optional[str] = None

    # Compliance mapping
    compliance_frameworks: List[str] = field(default_factory=list)
    regulatory_requirements: Dict[str, str] = field(default_factory=dict)

    # Remediation information
    remediation_guidance: str = ""
    remediation_effort: str = "UNKNOWN"  # TRIVIAL, MINOR, MAJOR, EXTENSIVE
    estimated_fix_time_hours: Optional[int] = None

    # Risk assessment
    business_impact: str = "UNKNOWN"  # MINIMAL, MODERATE, SIGNIFICANT, SEVERE
    exploitability: str = "UNKNOWN"  # THEORETICAL, DIFFICULT, MODERATE, EASY
    risk_score: float = 0.0

    # Tracking information
    assigned_to: Optional[str] = None
    assigned_team: Optional[str] = None
    due_date: Optional[datetime] = None
    resolution_timestamp: Optional[datetime] = None

    # Comments and history
    comments: List[Dict[str, Any]] = field(default_factory=list)
    status_history: List[Dict[str, Any]] = field(default_factory=list)

    # Metadata
    tags: List[str] = field(default_factory=list)
    external_references: List[str] = field(default_factory=list)
    custom_fields: Dict[str, Any] = field(default_factory=dict)

    # Automation
    auto_created: bool = True
    auto_assignable: bool = False
    requires_manual_review: bool = False

    def __post_init__(self):
        """Post-initialization processing."""
        if not self.issue_id:
            self.issue_id = str(uuid.uuid4())

        # Initialize status history
        if not self.status_history:
            self.status_history.append({
                "status": self.status.value,
                "timestamp": self.discovery_timestamp.isoformat(),
                "comment": "Issue automatically created"
            })

        # Calculate initial risk score if not provided
        if self.risk_score == 0.0:
            self.risk_score = self._calculate_risk_score()

    def _calculate_risk_score(self) -> float:
        """Calculate risk score based on various factors."""
        # Base score from CVSS if available
        base_score = self.cvss_score or 0.0

        # Priority weight
        priority_weights = {
            IssuePriority.CRITICAL: 1.0,
            IssuePriority.HIGH: 0.8,
            IssuePriority.MEDIUM: 0.6,
            IssuePriority.LOW: 0.4,
            IssuePriority.INFO: 0.2
        }

        # Business impact weight
        impact_weights = {
            "SEVERE": 1.0,
            "SIGNIFICANT": 0.8,
            "MODERATE": 0.6,
            "MINIMAL": 0.4,
            "UNKNOWN": 0.5
        }

        # Exploitability weight
        exploit_weights = {
            "EASY": 1.0,
            "MODERATE": 0.8,
            "DIFFICULT": 0.6,
            "THEORETICAL": 0.4,
            "UNKNOWN": 0.5
        }

        priority_weight = priority_weights.get(self.priority, 0.5)
        impact_weight = impact_weights.get(self.business_impact, 0.5)
        exploit_weight = exploit_weights.get(self.exploitability, 0.5)

        # Confidence factor
        confidence_factor = self.confidence

        # Calculate weighted score
        if base_score > 0:
            risk_score = base_score * priority_weight * impact_weight * exploit_weight * confidence_factor
        else:
            # Fallback calculation without CVSS
            risk_score = 10.0 * priority_weight * impact_weight * exploit_weight * confidence_factor

        return min(risk_score, 10.0)


@dataclass
class SecurityMetrics:
    """Security metrics aggregation."""
    timestamp: datetime
    period: str  # hourly, daily, weekly, monthly

    # Issue metrics
    total_issues: int = 0
    new_issues: int = 0
    resolved_issues: int = 0
    critical_issues: int = 0
    high_issues: int = 0
    medium_issues: int = 0
    low_issues: int = 0

    # Category breakdown
    vulnerability_count: int = 0
    misconfiguration_count: int = 0
    secret_exposure_count: int = 0
    compliance_violation_count: int = 0

    # Time-based metrics
    mean_time_to_detection: Optional[float] = None  # hours
    mean_time_to_resolution: Optional[float] = None  # hours
    mean_time_to_assignment: Optional[float] = None  # hours

    # Risk metrics
    average_risk_score: float = 0.0
    total_risk_exposure: float = 0.0
    risk_trend: str = "STABLE"  # INCREASING, DECREASING, STABLE

    # Compliance metrics
    compliance_scores: Dict[str, float] = field(default_factory=dict)
    policy_violations: int = 0

    # Scanner metrics
    scanner_coverage: Dict[str, int] = field(default_factory=dict)
    false_positive_rate: float = 0.0

    # Team performance
    team_metrics: Dict[str, Dict[str, Any]] = field(default_factory=dict)


@dataclass
class SecurityTrend:
    """Security trend analysis."""
    metric_name: str
    time_period: str
    values: List[float]
    timestamps: List[datetime]
    trend_direction: str  # UP, DOWN, STABLE
    trend_strength: float  # 0.0 to 1.0
    forecast: Optional[List[float]] = None
    confidence_interval: Optional[List[float]] = None


class SecurityIssueTracker:
    """
    Enterprise security issue tracking and metrics collection system.

    Features:
    - Comprehensive issue lifecycle management
    - Advanced metrics collection and analysis
    - Trend analysis and forecasting
    - Compliance reporting
    - Integration with multiple security scanners
    - Automated workflow management
    """

    def __init__(self, database_path: Optional[str] = None, redis_manager=None):
        """Initialize security issue tracker."""
        self.logger = logging.getLogger(__name__)
        self.database_path = database_path or "/tmp/nova_forge_security_tracker.db"
        self.redis_manager = redis_manager

        # In-memory caches
        self.issues_cache: Dict[str, SecurityIssue] = {}
        self.metrics_cache: deque = deque(maxlen=1000)

        # Workflow automation
        self.auto_assignment_rules: List[Dict[str, Any]] = []
        self.escalation_rules: List[Dict[str, Any]] = []
        self.notification_handlers: List[Any] = []

        # Metrics calculation
        self.metrics_aggregation_intervals = ["hourly", "daily", "weekly", "monthly"]

        # Initialize database
        asyncio.create_task(self._initialize_database())

    async def _initialize_database(self):
        """Initialize SQLite database for persistent storage."""
        try:
            # Create database tables
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            # Issues table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS security_issues (
                    issue_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT,
                    category TEXT,
                    priority TEXT,
                    status TEXT,
                    severity TEXT,
                    confidence REAL,
                    source_scanner TEXT,
                    source_scan_id TEXT,
                    discovery_timestamp TIMESTAMP,
                    affected_components TEXT,
                    file_path TEXT,
                    line_number INTEGER,
                    cve_id TEXT,
                    cwe_ids TEXT,
                    cvss_score REAL,
                    compliance_frameworks TEXT,
                    remediation_guidance TEXT,
                    business_impact TEXT,
                    exploitability TEXT,
                    risk_score REAL,
                    assigned_to TEXT,
                    assigned_team TEXT,
                    due_date TIMESTAMP,
                    resolution_timestamp TIMESTAMP,
                    tags TEXT,
                    custom_fields TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Metrics table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS security_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TIMESTAMP,
                    period TEXT,
                    total_issues INTEGER,
                    new_issues INTEGER,
                    resolved_issues INTEGER,
                    critical_issues INTEGER,
                    high_issues INTEGER,
                    medium_issues INTEGER,
                    low_issues INTEGER,
                    vulnerability_count INTEGER,
                    misconfiguration_count INTEGER,
                    secret_exposure_count INTEGER,
                    compliance_violation_count INTEGER,
                    mean_time_to_detection REAL,
                    mean_time_to_resolution REAL,
                    average_risk_score REAL,
                    total_risk_exposure REAL,
                    compliance_scores TEXT,
                    scanner_coverage TEXT,
                    false_positive_rate REAL
                )
            """)

            # Comments table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS issue_comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    issue_id TEXT,
                    author TEXT,
                    content TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (issue_id) REFERENCES security_issues (issue_id)
                )
            """)

            # Status history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS status_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    issue_id TEXT,
                    old_status TEXT,
                    new_status TEXT,
                    changed_by TEXT,
                    comment TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (issue_id) REFERENCES security_issues (issue_id)
                )
            """)

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_issues_status ON security_issues (status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_issues_priority ON security_issues (priority)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_issues_category ON security_issues (category)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_issues_discovery ON security_issues (discovery_timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_metrics_timestamp ON security_metrics (timestamp)")

            conn.commit()
            conn.close()

            self.logger.info("Security issue tracker database initialized")

        except Exception as e:
            self.logger.error(f"Failed to initialize database: {e}")

    async def create_issue(self, issue: SecurityIssue) -> str:
        """Create a new security issue."""
        try:
            # Apply auto-assignment rules
            await self._apply_auto_assignment(issue)

            # Store in database
            await self._store_issue_in_db(issue)

            # Cache the issue
            self.issues_cache[issue.issue_id] = issue

            # Send notifications
            await self._send_issue_notifications(issue, "created")

            self.logger.info(f"Created security issue: {issue.issue_id} - {issue.title}")
            return issue.issue_id

        except Exception as e:
            self.logger.error(f"Failed to create issue: {e}")
            raise

    async def update_issue(
        self,
        issue_id: str,
        updates: Dict[str, Any],
        updated_by: Optional[str] = None
    ) -> bool:
        """Update an existing security issue."""
        try:
            issue = await self.get_issue(issue_id)
            if not issue:
                return False

            old_status = issue.status

            # Apply updates
            for field, value in updates.items():
                if hasattr(issue, field):
                    setattr(issue, field, value)

            # Track status changes
            if old_status != issue.status:
                await self._record_status_change(issue, old_status, updated_by)

            # Update in database
            await self._update_issue_in_db(issue)

            # Update cache
            self.issues_cache[issue_id] = issue

            # Send notifications
            await self._send_issue_notifications(issue, "updated")

            self.logger.info(f"Updated security issue: {issue_id}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to update issue {issue_id}: {e}")
            return False

    async def get_issue(self, issue_id: str) -> Optional[SecurityIssue]:
        """Get a security issue by ID."""
        # Check cache first
        if issue_id in self.issues_cache:
            return self.issues_cache[issue_id]

        # Load from database
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM security_issues WHERE issue_id = ?", (issue_id,))
            row = cursor.fetchone()

            if row:
                issue = await self._row_to_issue(row)
                self.issues_cache[issue_id] = issue
                return issue

            conn.close()

        except Exception as e:
            self.logger.error(f"Failed to get issue {issue_id}: {e}")

        return None

    async def search_issues(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[SecurityIssue]:
        """Search for security issues with filters."""
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            # Build query
            query = "SELECT * FROM security_issues WHERE 1=1"
            params = []

            if filters:
                if "status" in filters:
                    query += " AND status = ?"
                    params.append(filters["status"])

                if "priority" in filters:
                    query += " AND priority = ?"
                    params.append(filters["priority"])

                if "category" in filters:
                    query += " AND category = ?"
                    params.append(filters["category"])

                if "assigned_to" in filters:
                    query += " AND assigned_to = ?"
                    params.append(filters["assigned_to"])

                if "assigned_team" in filters:
                    query += " AND assigned_team = ?"
                    params.append(filters["assigned_team"])

                if "since" in filters:
                    query += " AND discovery_timestamp >= ?"
                    params.append(filters["since"])

                if "until" in filters:
                    query += " AND discovery_timestamp <= ?"
                    params.append(filters["until"])

            query += " ORDER BY discovery_timestamp DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor.execute(query, params)
            rows = cursor.fetchall()

            issues = []
            for row in rows:
                issue = await self._row_to_issue(row)
                issues.append(issue)

            conn.close()
            return issues

        except Exception as e:
            self.logger.error(f"Failed to search issues: {e}")
            return []

    async def add_comment(
        self,
        issue_id: str,
        content: str,
        author: Optional[str] = None
    ) -> bool:
        """Add a comment to a security issue."""
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO issue_comments (issue_id, author, content)
                VALUES (?, ?, ?)
            """, (issue_id, author or "system", content))

            conn.commit()
            conn.close()

            # Update issue cache
            if issue_id in self.issues_cache:
                issue = self.issues_cache[issue_id]
                issue.comments.append({
                    "author": author or "system",
                    "content": content,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })

            self.logger.info(f"Added comment to issue {issue_id}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to add comment to issue {issue_id}: {e}")
            return False

    async def bulk_import_issues(
        self,
        issues: List[SecurityIssue],
        source_scanner: str,
        scan_id: str
    ) -> Dict[str, Any]:
        """Bulk import security issues from scanner results."""
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        errors = []

        for issue in issues:
            try:
                # Check for duplicates
                existing_issue = await self._find_duplicate_issue(issue)

                if existing_issue:
                    # Update existing issue
                    updates = {
                        "discovery_timestamp": issue.discovery_timestamp,
                        "source_scan_id": scan_id
                    }
                    await self.update_issue(existing_issue.issue_id, updates)
                    updated_count += 1
                else:
                    # Create new issue
                    issue.source_scanner = source_scanner
                    issue.source_scan_id = scan_id
                    await self.create_issue(issue)
                    imported_count += 1

            except Exception as e:
                errors.append(f"Failed to import issue '{issue.title}': {e}")
                skipped_count += 1

        # Update metrics after bulk import
        await self._update_metrics()

        return {
            "imported": imported_count,
            "updated": updated_count,
            "skipped": skipped_count,
            "errors": errors
        }

    async def calculate_metrics(
        self,
        period: str = "daily",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> SecurityMetrics:
        """Calculate security metrics for a given period."""
        try:
            end_date = end_date or datetime.now(timezone.utc)
            start_date = start_date or (end_date - timedelta(days=1))

            # Get issues for the period
            issues = await self.search_issues(
                filters={
                    "since": start_date.isoformat(),
                    "until": end_date.isoformat()
                },
                limit=10000
            )

            # Calculate metrics
            metrics = SecurityMetrics(
                timestamp=end_date,
                period=period
            )

            # Basic counts
            metrics.total_issues = len(issues)
            metrics.new_issues = len([i for i in issues if i.discovery_timestamp >= start_date])

            # Priority breakdown
            priority_counts = defaultdict(int)
            category_counts = defaultdict(int)
            risk_scores = []

            for issue in issues:
                priority_counts[issue.priority.value] += 1
                category_counts[issue.category.value] += 1
                risk_scores.append(issue.risk_score)

            metrics.critical_issues = priority_counts.get("critical", 0)
            metrics.high_issues = priority_counts.get("high", 0)
            metrics.medium_issues = priority_counts.get("medium", 0)
            metrics.low_issues = priority_counts.get("low", 0)

            metrics.vulnerability_count = category_counts.get("vulnerability", 0)
            metrics.misconfiguration_count = category_counts.get("misconfiguration", 0)
            metrics.secret_exposure_count = category_counts.get("secret_exposure", 0)
            metrics.compliance_violation_count = category_counts.get("compliance_violation", 0)

            # Risk metrics
            if risk_scores:
                metrics.average_risk_score = np.mean(risk_scores)
                metrics.total_risk_exposure = np.sum(risk_scores)

            # Time-based metrics
            metrics.mean_time_to_resolution = await self._calculate_mean_time_to_resolution(issues)

            # Store metrics
            await self._store_metrics_in_db(metrics)

            return metrics

        except Exception as e:
            self.logger.error(f"Failed to calculate metrics: {e}")
            return SecurityMetrics(timestamp=datetime.now(timezone.utc), period=period)

    async def generate_trend_analysis(
        self,
        metric_name: str,
        days: int = 30
    ) -> SecurityTrend:
        """Generate trend analysis for a specific metric."""
        try:
            conn = sqlite3.connect(self.database_path)
            cursor = conn.cursor()

            # Get historical data
            end_date = datetime.now(timezone.utc)
            start_date = end_date - timedelta(days=days)

            cursor.execute("""
                SELECT timestamp, total_issues, critical_issues, high_issues,
                       average_risk_score, total_risk_exposure
                FROM security_metrics
                WHERE timestamp BETWEEN ? AND ?
                ORDER BY timestamp
            """, (start_date.isoformat(), end_date.isoformat()))

            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return SecurityTrend(
                    metric_name=metric_name,
                    time_period=f"{days} days",
                    values=[],
                    timestamps=[],
                    trend_direction="STABLE",
                    trend_strength=0.0
                )

            # Extract data
            timestamps = [datetime.fromisoformat(row[0]) for row in rows]

            metric_index_map = {
                "total_issues": 1,
                "critical_issues": 2,
                "high_issues": 3,
                "average_risk_score": 4,
                "total_risk_exposure": 5
            }

            metric_index = metric_index_map.get(metric_name, 1)
            values = [float(row[metric_index] or 0) for row in rows]

            # Calculate trend
            trend_direction, trend_strength = self._calculate_trend(values)

            # Generate forecast (simple linear regression)
            forecast = self._generate_forecast(values, 7)  # 7 days forecast

            return SecurityTrend(
                metric_name=metric_name,
                time_period=f"{days} days",
                values=values,
                timestamps=timestamps,
                trend_direction=trend_direction,
                trend_strength=trend_strength,
                forecast=forecast
            )

        except Exception as e:
            self.logger.error(f"Failed to generate trend analysis: {e}")
            return SecurityTrend(
                metric_name=metric_name,
                time_period=f"{days} days",
                values=[],
                timestamps=[],
                trend_direction="STABLE",
                trend_strength=0.0
            )

    async def generate_compliance_report(
        self,
        frameworks: Optional[List[str]] = None,
        period_days: int = 30
    ) -> Dict[str, Any]:
        """Generate compliance report for specified frameworks."""
        try:
            end_date = datetime.now(timezone.utc)
            start_date = end_date - timedelta(days=period_days)

            # Get all issues in the period
            issues = await self.search_issues(
                filters={
                    "since": start_date.isoformat(),
                    "until": end_date.isoformat()
                },
                limit=10000
            )

            frameworks = frameworks or ["SOX", "GDPR", "HIPAA", "PCI_DSS", "ISO_27001"]

            report = {
                "report_timestamp": end_date.isoformat(),
                "period_days": period_days,
                "frameworks": {}
            }

            for framework in frameworks:
                framework_issues = [
                    issue for issue in issues
                    if framework in issue.compliance_frameworks
                ]

                # Calculate compliance score
                total_issues = len(framework_issues)
                resolved_issues = len([
                    issue for issue in framework_issues
                    if issue.status in [IssueStatus.RESOLVED, IssueStatus.CLOSED]
                ])

                compliance_score = (resolved_issues / total_issues * 100) if total_issues > 0 else 100

                # Risk assessment
                critical_violations = len([
                    issue for issue in framework_issues
                    if issue.priority == IssuePriority.CRITICAL and issue.status == IssueStatus.OPEN
                ])

                report["frameworks"][framework] = {
                    "compliance_score": compliance_score,
                    "total_violations": total_issues,
                    "resolved_violations": resolved_issues,
                    "open_violations": total_issues - resolved_issues,
                    "critical_violations": critical_violations,
                    "risk_level": self._assess_compliance_risk(compliance_score, critical_violations),
                    "issues": [
                        {
                            "id": issue.issue_id,
                            "title": issue.title,
                            "priority": issue.priority.value,
                            "status": issue.status.value,
                            "discovery_date": issue.discovery_timestamp.isoformat()
                        }
                        for issue in framework_issues[:10]  # Top 10 issues
                    ]
                }

            return report

        except Exception as e:
            self.logger.error(f"Failed to generate compliance report: {e}")
            return {"error": str(e)}

    async def export_issues(
        self,
        format_type: str = "json",
        filters: Optional[Dict[str, Any]] = None
    ) -> str:
        """Export security issues in specified format."""
        try:
            issues = await self.search_issues(filters, limit=10000)

            if format_type == "json":
                return json.dumps([asdict(issue) for issue in issues], indent=2, default=str)

            elif format_type == "csv":
                # Convert to CSV format
                data = []
                for issue in issues:
                    data.append({
                        "Issue ID": issue.issue_id,
                        "Title": issue.title,
                        "Category": issue.category.value,
                        "Priority": issue.priority.value,
                        "Status": issue.status.value,
                        "Severity": issue.severity,
                        "Risk Score": issue.risk_score,
                        "Discovery Date": issue.discovery_timestamp.isoformat(),
                        "Assigned To": issue.assigned_to,
                        "CVE ID": issue.cve_id,
                        "CVSS Score": issue.cvss_score
                    })

                df = pd.DataFrame(data)
                return df.to_csv(index=False)

            else:
                raise ValueError(f"Unsupported export format: {format_type}")

        except Exception as e:
            self.logger.error(f"Failed to export issues: {e}")
            return ""

    # Private helper methods

    async def _apply_auto_assignment(self, issue: SecurityIssue):
        """Apply automatic assignment rules to an issue."""
        for rule in self.auto_assignment_rules:
            if self._matches_rule(issue, rule):
                issue.assigned_to = rule.get("assigned_to")
                issue.assigned_team = rule.get("assigned_team")
                break

    def _matches_rule(self, issue: SecurityIssue, rule: Dict[str, Any]) -> bool:
        """Check if an issue matches an assignment rule."""
        conditions = rule.get("conditions", {})

        for field, expected_value in conditions.items():
            if hasattr(issue, field):
                actual_value = getattr(issue, field)
                if isinstance(actual_value, Enum):
                    actual_value = actual_value.value
                if actual_value != expected_value:
                    return False

        return True

    async def _store_issue_in_db(self, issue: SecurityIssue):
        """Store issue in database."""
        conn = sqlite3.connect(self.database_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO security_issues (
                issue_id, title, description, category, priority, status,
                severity, confidence, source_scanner, source_scan_id,
                discovery_timestamp, affected_components, file_path,
                line_number, cve_id, cwe_ids, cvss_score,
                compliance_frameworks, remediation_guidance,
                business_impact, exploitability, risk_score,
                assigned_to, assigned_team, due_date,
                resolution_timestamp, tags, custom_fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            issue.issue_id, issue.title, issue.description,
            issue.category.value, issue.priority.value, issue.status.value,
            issue.severity, issue.confidence, issue.source_scanner,
            issue.source_scan_id, issue.discovery_timestamp.isoformat(),
            json.dumps(issue.affected_components), issue.file_path,
            issue.line_number, issue.cve_id, json.dumps(issue.cwe_ids),
            issue.cvss_score, json.dumps(issue.compliance_frameworks),
            issue.remediation_guidance, issue.business_impact,
            issue.exploitability, issue.risk_score, issue.assigned_to,
            issue.assigned_team,
            issue.due_date.isoformat() if issue.due_date else None,
            issue.resolution_timestamp.isoformat() if issue.resolution_timestamp else None,
            json.dumps(issue.tags), json.dumps(issue.custom_fields)
        ))

        conn.commit()
        conn.close()

    async def _update_issue_in_db(self, issue: SecurityIssue):
        """Update issue in database."""
        await self._store_issue_in_db(issue)  # SQLite REPLACE handles updates

    async def _row_to_issue(self, row) -> SecurityIssue:
        """Convert database row to SecurityIssue object."""
        # This would implement the conversion logic
        # For brevity, showing simplified version
        return SecurityIssue(
            issue_id=row[0],
            title=row[1],
            description=row[2] or "",
            category=IssueCategory(row[3]),
            priority=IssuePriority(row[4]),
            status=IssueStatus(row[5]),
            severity=row[6],
            confidence=row[7] or 0.0,
            source_scanner=row[8] or "",
            source_scan_id=row[9] or "",
            discovery_timestamp=datetime.fromisoformat(row[10])
        )

    async def _find_duplicate_issue(self, issue: SecurityIssue) -> Optional[SecurityIssue]:
        """Find duplicate issues based on key attributes."""
        # Create hash of key attributes
        key_attributes = f"{issue.title}{issue.file_path}{issue.line_number}{issue.cve_id}"
        issue_hash = hashlib.md5(key_attributes.encode()).hexdigest()

        # Search for similar issues
        existing_issues = await self.search_issues(
            filters={"status": "open"},
            limit=1000
        )

        for existing_issue in existing_issues:
            existing_key = f"{existing_issue.title}{existing_issue.file_path}{existing_issue.line_number}{existing_issue.cve_id}"
            existing_hash = hashlib.md5(existing_key.encode()).hexdigest()

            if issue_hash == existing_hash:
                return existing_issue

        return None

    async def _record_status_change(self, issue: SecurityIssue, old_status: IssueStatus, changed_by: Optional[str]):
        """Record status change in history."""
        conn = sqlite3.connect(self.database_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO status_history (issue_id, old_status, new_status, changed_by)
            VALUES (?, ?, ?, ?)
        """, (issue.issue_id, old_status.value, issue.status.value, changed_by or "system"))

        conn.commit()
        conn.close()

    async def _send_issue_notifications(self, issue: SecurityIssue, action: str):
        """Send notifications for issue events."""
        for handler in self.notification_handlers:
            try:
                await handler(issue, action)
            except Exception as e:
                self.logger.error(f"Notification handler failed: {e}")

    async def _calculate_mean_time_to_resolution(self, issues: List[SecurityIssue]) -> Optional[float]:
        """Calculate mean time to resolution for resolved issues."""
        resolved_issues = [
            issue for issue in issues
            if issue.status in [IssueStatus.RESOLVED, IssueStatus.CLOSED]
            and issue.resolution_timestamp
        ]

        if not resolved_issues:
            return None

        resolution_times = []
        for issue in resolved_issues:
            time_diff = issue.resolution_timestamp - issue.discovery_timestamp
            resolution_times.append(time_diff.total_seconds() / 3600)  # Convert to hours

        return np.mean(resolution_times)

    async def _store_metrics_in_db(self, metrics: SecurityMetrics):
        """Store metrics in database."""
        conn = sqlite3.connect(self.database_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO security_metrics (
                timestamp, period, total_issues, new_issues, resolved_issues,
                critical_issues, high_issues, medium_issues, low_issues,
                vulnerability_count, misconfiguration_count, secret_exposure_count,
                compliance_violation_count, mean_time_to_detection,
                mean_time_to_resolution, average_risk_score, total_risk_exposure,
                compliance_scores, scanner_coverage, false_positive_rate
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            metrics.timestamp.isoformat(), metrics.period, metrics.total_issues,
            metrics.new_issues, metrics.resolved_issues, metrics.critical_issues,
            metrics.high_issues, metrics.medium_issues, metrics.low_issues,
            metrics.vulnerability_count, metrics.misconfiguration_count,
            metrics.secret_exposure_count, metrics.compliance_violation_count,
            metrics.mean_time_to_detection, metrics.mean_time_to_resolution,
            metrics.average_risk_score, metrics.total_risk_exposure,
            json.dumps(metrics.compliance_scores), json.dumps(metrics.scanner_coverage),
            metrics.false_positive_rate
        ))

        conn.commit()
        conn.close()

    def _calculate_trend(self, values: List[float]) -> tuple[str, float]:
        """Calculate trend direction and strength."""
        if len(values) < 2:
            return "STABLE", 0.0

        # Simple linear regression
        x = np.arange(len(values))
        y = np.array(values)

        slope, _ = np.polyfit(x, y, 1)

        # Determine trend direction
        if slope > 0.1:
            direction = "UP"
        elif slope < -0.1:
            direction = "DOWN"
        else:
            direction = "STABLE"

        # Calculate strength (correlation coefficient)
        correlation = np.corrcoef(x, y)[0, 1] if len(values) > 2 else 0.0
        strength = abs(correlation)

        return direction, strength

    def _generate_forecast(self, values: List[float], forecast_days: int) -> List[float]:
        """Generate simple forecast using linear regression."""
        if len(values) < 3:
            return []

        x = np.arange(len(values))
        y = np.array(values)

        # Fit linear model
        slope, intercept = np.polyfit(x, y, 1)

        # Generate forecast
        forecast_x = np.arange(len(values), len(values) + forecast_days)
        forecast = slope * forecast_x + intercept

        return forecast.tolist()

    def _assess_compliance_risk(self, compliance_score: float, critical_violations: int) -> str:
        """Assess compliance risk level."""
        if critical_violations > 0 or compliance_score < 50:
            return "HIGH"
        elif compliance_score < 80:
            return "MEDIUM"
        else:
            return "LOW"

    async def _update_metrics(self):
        """Update metrics cache."""
        metrics = await self.calculate_metrics()
        self.metrics_cache.append(metrics)


# Example usage and CLI interface
async def main():
    """Main CLI interface for security issue tracker."""
    import argparse

    parser = argparse.ArgumentParser(description="Nova Forge Security Issue Tracker")
    parser.add_argument("command", choices=["create", "list", "update", "metrics", "trends", "export"])
    parser.add_argument("--title", help="Issue title")
    parser.add_argument("--description", help="Issue description")
    parser.add_argument("--priority", choices=["critical", "high", "medium", "low"])
    parser.add_argument("--category", choices=["vulnerability", "misconfiguration", "secret_exposure"])
    parser.add_argument("--issue-id", help="Issue ID for update operations")
    parser.add_argument("--format", choices=["json", "csv"], default="json")
    parser.add_argument("--days", type=int, default=30, help="Number of days for analysis")
    parser.add_argument("--database", help="Database file path")

    args = parser.parse_args()

    # Initialize tracker
    tracker = SecurityIssueTracker(database_path=args.database)

    if args.command == "create":
        if not args.title:
            print("Title is required for creating issues")
            return

        issue = SecurityIssue(
            issue_id="",
            title=args.title,
            description=args.description or "",
            category=IssueCategory(args.category or "vulnerability"),
            priority=IssuePriority(args.priority or "medium"),
            status=IssueStatus.OPEN,
            severity=args.priority.upper() if args.priority else "MEDIUM",
            confidence=0.8,
            source_scanner="manual",
            source_scan_id="cli",
            discovery_timestamp=datetime.now(timezone.utc)
        )

        issue_id = await tracker.create_issue(issue)
        print(f"Created issue: {issue_id}")

    elif args.command == "list":
        issues = await tracker.search_issues(limit=50)
        print(json.dumps([asdict(issue) for issue in issues], indent=2, default=str))

    elif args.command == "metrics":
        metrics = await tracker.calculate_metrics(period="daily")
        print(json.dumps(asdict(metrics), indent=2, default=str))

    elif args.command == "trends":
        trend = await tracker.generate_trend_analysis("total_issues", args.days)
        print(json.dumps(asdict(trend), indent=2, default=str))

    elif args.command == "export":
        exported_data = await tracker.export_issues(format_type=args.format)
        print(exported_data)


if __name__ == "__main__":
    asyncio.run(main())