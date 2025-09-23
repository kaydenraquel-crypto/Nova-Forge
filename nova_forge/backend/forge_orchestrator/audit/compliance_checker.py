"""Compliance checking and validation for Nova Forge audit trails.

This module provides comprehensive compliance checking capabilities
for various regulatory frameworks and security standards.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable, Union

from .audit_logger import AuditEvent, AuditLogger, EventType, EventLevel


class ComplianceFramework(str, Enum):
    """Supported compliance frameworks."""

    SOX = "sox"  # Sarbanes-Oxley Act
    GDPR = "gdpr"  # General Data Protection Regulation
    HIPAA = "hipaa"  # Health Insurance Portability and Accountability Act
    PCI_DSS = "pci_dss"  # Payment Card Industry Data Security Standard
    ISO_27001 = "iso_27001"  # ISO/IEC 27001
    NIST = "nist"  # NIST Cybersecurity Framework
    CUSTOM = "custom"  # Custom compliance requirements


class ComplianceStatus(str, Enum):
    """Compliance check results."""

    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    WARNING = "warning"
    UNKNOWN = "unknown"


@dataclass
class ComplianceRule:
    """Represents a compliance rule to be validated."""

    rule_id: str
    framework: ComplianceFramework
    title: str
    description: str
    severity: str  # critical, high, medium, low
    requirement: str  # The actual compliance requirement text
    check_function: str  # Name of the function to run the check
    parameters: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


@dataclass
class ComplianceResult:
    """Result of a compliance check."""

    rule_id: str
    status: ComplianceStatus
    title: str
    description: str
    severity: str
    findings: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)  # Event IDs
    remediation_steps: List[str] = field(default_factory=list)
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    details: Dict[str, Any] = field(default_factory=dict)


class ComplianceChecker:
    """Comprehensive compliance checking system for audit trails."""

    def __init__(
        self,
        audit_logger: AuditLogger,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize compliance checker."""
        self._audit_logger = audit_logger
        self._logger = logger or logging.getLogger("nova_forge.audit.compliance")
        self._rules: Dict[str, ComplianceRule] = {}
        self._check_functions: Dict[str, Callable] = {}

        # Register built-in compliance rules
        self._register_builtin_rules()
        self._register_check_functions()

    def add_rule(self, rule: ComplianceRule) -> None:
        """Add a compliance rule."""
        self._rules[rule.rule_id] = rule
        self._logger.info("Added compliance rule: %s (%s)", rule.rule_id, rule.framework.value)

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a compliance rule."""
        if rule_id in self._rules:
            del self._rules[rule_id]
            self._logger.info("Removed compliance rule: %s", rule_id)
            return True
        return False

    def check_compliance(
        self,
        framework: Optional[ComplianceFramework] = None,
        rule_ids: Optional[List[str]] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Dict[str, ComplianceResult]:
        """Run compliance checks and return results."""

        # Determine which rules to check
        rules_to_check = self._get_rules_to_check(framework, rule_ids)

        # Get audit events for the time period
        events = self._get_audit_events(start_time, end_time)

        results = {}

        for rule in rules_to_check:
            if not rule.enabled:
                continue

            try:
                result = self._execute_rule_check(rule, events)
                results[rule.rule_id] = result
                self._logger.debug(
                    "Compliance check completed: %s -> %s",
                    rule.rule_id,
                    result.status.value
                )
            except Exception as e:
                self._logger.error("Error checking compliance rule %s: %s", rule.rule_id, e)
                results[rule.rule_id] = ComplianceResult(
                    rule_id=rule.rule_id,
                    status=ComplianceStatus.UNKNOWN,
                    title=rule.title,
                    description=f"Error executing rule: {e}",
                    severity=rule.severity
                )

        return results

    def generate_compliance_report(
        self,
        framework: Optional[ComplianceFramework] = None,
        include_compliant: bool = True
    ) -> Dict[str, Any]:
        """Generate a comprehensive compliance report."""

        results = self.check_compliance(framework=framework)

        # Calculate summary statistics
        total_rules = len(results)
        compliant_count = sum(1 for r in results.values() if r.status == ComplianceStatus.COMPLIANT)
        non_compliant_count = sum(1 for r in results.values() if r.status == ComplianceStatus.NON_COMPLIANT)
        warning_count = sum(1 for r in results.values() if r.status == ComplianceStatus.WARNING)
        unknown_count = sum(1 for r in results.values() if r.status == ComplianceStatus.UNKNOWN)

        # Group by severity
        critical_issues = [r for r in results.values() if r.severity == "critical" and r.status == ComplianceStatus.NON_COMPLIANT]
        high_issues = [r for r in results.values() if r.severity == "high" and r.status == ComplianceStatus.NON_COMPLIANT]

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "framework": framework.value if framework else "all",
            "summary": {
                "total_rules": total_rules,
                "compliant": compliant_count,
                "non_compliant": non_compliant_count,
                "warnings": warning_count,
                "unknown": unknown_count,
                "compliance_percentage": (compliant_count / total_rules * 100) if total_rules > 0 else 0
            },
            "critical_issues": len(critical_issues),
            "high_priority_issues": len(high_issues),
            "detailed_results": []
        }

        # Add detailed results
        for result in results.values():
            if include_compliant or result.status != ComplianceStatus.COMPLIANT:
                report["detailed_results"].append({
                    "rule_id": result.rule_id,
                    "title": result.title,
                    "status": result.status.value,
                    "severity": result.severity,
                    "findings_count": len(result.findings),
                    "has_remediation": len(result.remediation_steps) > 0
                })

        return report

    def _register_builtin_rules(self) -> None:
        """Register built-in compliance rules."""

        # SOX Compliance Rules
        self.add_rule(ComplianceRule(
            rule_id="sox_001",
            framework=ComplianceFramework.SOX,
            title="Administrative Access Logging",
            description="All administrative access must be logged with user identification",
            severity="critical",
            requirement="SOX Section 404 - Administrative access controls and logging",
            check_function="check_admin_access_logging"
        ))

        self.add_rule(ComplianceRule(
            rule_id="sox_002",
            framework=ComplianceFramework.SOX,
            title="Data Modification Audit Trail",
            description="All data modifications must have complete audit trails",
            severity="high",
            requirement="SOX Section 302/404 - Data integrity and change tracking",
            check_function="check_data_modification_trail"
        ))

        # GDPR Compliance Rules
        self.add_rule(ComplianceRule(
            rule_id="gdpr_001",
            framework=ComplianceFramework.GDPR,
            title="Data Access Logging",
            description="All personal data access must be logged",
            severity="high",
            requirement="GDPR Article 30 - Records of processing activities",
            check_function="check_data_access_logging"
        ))

        self.add_rule(ComplianceRule(
            rule_id="gdpr_002",
            framework=ComplianceFramework.GDPR,
            title="Data Deletion Audit",
            description="Data deletion requests must be properly audited",
            severity="high",
            requirement="GDPR Article 17 - Right to erasure",
            check_function="check_data_deletion_audit"
        ))

        # PCI DSS Compliance Rules
        self.add_rule(ComplianceRule(
            rule_id="pci_001",
            framework=ComplianceFramework.PCI_DSS,
            title="Access Control Logging",
            description="All access to cardholder data environments must be logged",
            severity="critical",
            requirement="PCI DSS Requirement 10.2 - Audit trail for access",
            check_function="check_access_control_logging"
        ))

        # ISO 27001 Rules
        self.add_rule(ComplianceRule(
            rule_id="iso_001",
            framework=ComplianceFramework.ISO_27001,
            title="Security Event Monitoring",
            description="Security events must be monitored and logged",
            severity="high",
            requirement="ISO 27001 A.12.4.1 - Event logging",
            check_function="check_security_event_monitoring"
        ))

    def _register_check_functions(self) -> None:
        """Register compliance check functions."""
        self._check_functions.update({
            "check_admin_access_logging": self._check_admin_access_logging,
            "check_data_modification_trail": self._check_data_modification_trail,
            "check_data_access_logging": self._check_data_access_logging,
            "check_data_deletion_audit": self._check_data_deletion_audit,
            "check_access_control_logging": self._check_access_control_logging,
            "check_security_event_monitoring": self._check_security_event_monitoring,
        })

    def _get_rules_to_check(
        self,
        framework: Optional[ComplianceFramework],
        rule_ids: Optional[List[str]]
    ) -> List[ComplianceRule]:
        """Get the list of rules to check."""

        if rule_ids:
            return [self._rules[rule_id] for rule_id in rule_ids if rule_id in self._rules]

        if framework:
            return [rule for rule in self._rules.values() if rule.framework == framework]

        return list(self._rules.values())

    def _get_audit_events(
        self,
        start_time: Optional[datetime],
        end_time: Optional[datetime]
    ) -> List[AuditEvent]:
        """Get audit events for the specified time period."""

        if not start_time:
            start_time = datetime.now(timezone.utc) - timedelta(days=30)
        if not end_time:
            end_time = datetime.now(timezone.utc)

        return self._audit_logger.query_events(
            start_time=start_time,
            end_time=end_time,
            limit=50000  # Adjust based on needs
        )

    def _execute_rule_check(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Execute a compliance rule check."""

        check_function = self._check_functions.get(rule.check_function)
        if not check_function:
            raise ValueError(f"Unknown check function: {rule.check_function}")

        return check_function(rule, events)

    # Compliance Check Functions

    def _check_admin_access_logging(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Check that administrative access is properly logged."""

        admin_events = [
            e for e in events
            if e.event_type in [
                EventType.USER_CREATED,
                EventType.USER_MODIFIED,
                EventType.USER_DELETED,
                EventType.PERMISSION_GRANTED,
                EventType.PERMISSION_REVOKED,
                EventType.CONFIG_CHANGED
            ]
        ]

        findings = []
        evidence = []

        # Check for events without user identification
        events_without_user = [e for e in admin_events if not e.user_id]
        if events_without_user:
            findings.append(f"Found {len(events_without_user)} administrative events without user identification")
            evidence.extend([e.event_id for e in events_without_user[:10]])  # Include first 10 as evidence

        # Check for events without proper logging details
        events_without_details = [e for e in admin_events if not e.details]
        if events_without_details:
            findings.append(f"Found {len(events_without_details)} administrative events without detailed logging")

        status = ComplianceStatus.NON_COMPLIANT if findings else ComplianceStatus.COMPLIANT

        return ComplianceResult(
            rule_id=rule.rule_id,
            status=status,
            title=rule.title,
            description=rule.description,
            severity=rule.severity,
            findings=findings,
            evidence=evidence,
            remediation_steps=[
                "Ensure all administrative actions include user identification",
                "Implement detailed logging for administrative operations",
                "Review and update logging configuration"
            ] if findings else []
        )

    def _check_data_modification_trail(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Check that data modifications have proper audit trails."""

        data_events = [
            e for e in events
            if e.event_type in [EventType.DATA_WRITE, EventType.DATA_DELETE]
        ]

        findings = []
        evidence = []

        # Check for modifications without proper before/after tracking
        incomplete_trails = []
        for event in data_events:
            if not event.details or ("before" not in event.details and "after" not in event.details):
                incomplete_trails.append(event)

        if incomplete_trails:
            findings.append(f"Found {len(incomplete_trails)} data modifications without complete audit trails")
            evidence.extend([e.event_id for e in incomplete_trails[:10]])

        status = ComplianceStatus.NON_COMPLIANT if findings else ComplianceStatus.COMPLIANT

        return ComplianceResult(
            rule_id=rule.rule_id,
            status=status,
            title=rule.title,
            description=rule.description,
            severity=rule.severity,
            findings=findings,
            evidence=evidence,
            remediation_steps=[
                "Implement before/after value tracking for data modifications",
                "Ensure all data changes include complete audit details",
                "Review data modification logging procedures"
            ] if findings else []
        )

    def _check_data_access_logging(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Check that data access is properly logged."""

        access_events = [
            e for e in events
            if e.event_type == EventType.DATA_READ or
            (e.event_type == EventType.API_REQUEST and "data" in e.compliance_tags)
        ]

        findings = []
        evidence = []

        # Check for access without user context
        anonymous_access = [e for e in access_events if not e.user_id]
        if anonymous_access:
            findings.append(f"Found {len(anonymous_access)} data access events without user identification")
            evidence.extend([e.event_id for e in anonymous_access[:10]])

        status = ComplianceStatus.NON_COMPLIANT if findings else ComplianceStatus.COMPLIANT

        return ComplianceResult(
            rule_id=rule.rule_id,
            status=status,
            title=rule.title,
            description=rule.description,
            severity=rule.severity,
            findings=findings,
            evidence=evidence,
            remediation_steps=[
                "Implement user identification for all data access",
                "Review anonymous access patterns",
                "Enhance access logging mechanisms"
            ] if findings else []
        )

    def _check_data_deletion_audit(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Check that data deletion is properly audited."""

        deletion_events = [e for e in events if e.event_type == EventType.DATA_DELETE]

        findings = []
        evidence = []

        # Check each deletion for proper audit information
        for event in deletion_events:
            if not event.details or "reason" not in event.details:
                findings.append(f"Data deletion event {event.event_id} lacks deletion reason")
                evidence.append(event.event_id)

        status = ComplianceStatus.NON_COMPLIANT if findings else ComplianceStatus.COMPLIANT

        return ComplianceResult(
            rule_id=rule.rule_id,
            status=status,
            title=rule.title,
            description=rule.description,
            severity=rule.severity,
            findings=findings,
            evidence=evidence,
            remediation_steps=[
                "Require deletion reason for all data deletion operations",
                "Implement approval workflows for data deletion",
                "Enhance deletion audit logging"
            ] if findings else []
        )

    def _check_access_control_logging(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Check access control logging compliance."""

        access_events = [
            e for e in events
            if e.event_type in [
                EventType.USER_LOGIN,
                EventType.AUTH_FAILED,
                EventType.ACCESS_DENIED,
                EventType.API_REQUEST
            ]
        ]

        findings = []
        evidence = []

        # Check for missing source IP logging
        events_without_ip = [e for e in access_events if not e.source_ip]
        if events_without_ip:
            findings.append(f"Found {len(events_without_ip)} access events without source IP logging")
            evidence.extend([e.event_id for e in events_without_ip[:5]])

        status = ComplianceStatus.NON_COMPLIANT if findings else ComplianceStatus.COMPLIANT

        return ComplianceResult(
            rule_id=rule.rule_id,
            status=status,
            title=rule.title,
            description=rule.description,
            severity=rule.severity,
            findings=findings,
            evidence=evidence,
            remediation_steps=[
                "Ensure source IP is logged for all access events",
                "Review access logging configuration",
                "Implement comprehensive access control logging"
            ] if findings else []
        )

    def _check_security_event_monitoring(self, rule: ComplianceRule, events: List[AuditEvent]) -> ComplianceResult:
        """Check security event monitoring compliance."""

        security_events = [
            e for e in events
            if "security" in e.security_labels or
            e.event_type in [
                EventType.SECURITY_VIOLATION,
                EventType.SUSPICIOUS_ACTIVITY,
                EventType.AUTH_FAILED
            ]
        ]

        findings = []
        evidence = []

        # Check if security events are being generated
        if not security_events:
            findings.append("No security events found - monitoring may not be active")
        else:
            # Check for security events without proper classification
            unclassified_events = [
                e for e in security_events
                if not e.security_labels and not e.compliance_tags
            ]
            if unclassified_events:
                findings.append(f"Found {len(unclassified_events)} security events without proper classification")
                evidence.extend([e.event_id for e in unclassified_events[:5]])

        status = ComplianceStatus.NON_COMPLIANT if findings else ComplianceStatus.COMPLIANT

        return ComplianceResult(
            rule_id=rule.rule_id,
            status=status,
            title=rule.title,
            description=rule.description,
            severity=rule.severity,
            findings=findings,
            evidence=evidence,
            remediation_steps=[
                "Ensure security event monitoring is active",
                "Implement proper security event classification",
                "Review security monitoring configuration"
            ] if findings else []
        )


__all__ = [
    "ComplianceChecker",
    "ComplianceRule",
    "ComplianceResult",
    "ComplianceFramework",
    "ComplianceStatus"
]