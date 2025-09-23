"""Audit trail analysis and anomaly detection for Nova Forge.

This module provides advanced analysis capabilities for audit logs,
including pattern detection, anomaly identification, and security analytics.
"""

from __future__ import annotations

import logging
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Pattern, Set, Tuple, Union

from .audit_logger import AuditEvent, AuditLogger, EventType, EventLevel


@dataclass
class AuditPattern:
    """Represents a detected pattern in audit logs."""

    pattern_id: str
    pattern_type: str
    description: str
    occurrences: int
    first_seen: datetime
    last_seen: datetime
    confidence: float  # 0.0 to 1.0
    events: List[str] = field(default_factory=list)  # Event IDs
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AnomalyAlert:
    """Represents a detected anomaly requiring attention."""

    alert_id: str
    alert_type: str
    severity: str  # low, medium, high, critical
    description: str
    detected_at: datetime
    affected_user: Optional[str] = None
    affected_resource: Optional[str] = None
    confidence: float = 0.0
    evidence: List[str] = field(default_factory=list)  # Event IDs
    recommended_actions: List[str] = field(default_factory=list)


class AnomalyDetector:
    """Detects anomalous patterns in audit trails."""

    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize anomaly detector."""
        self._logger = logger or logging.getLogger("nova_forge.audit.anomaly")

        # Thresholds for anomaly detection
        self._failed_login_threshold = 5  # Failed logins per user per hour
        self._api_rate_threshold = 1000  # API calls per user per minute
        self._privilege_escalation_window = timedelta(minutes=5)
        self._unusual_access_threshold = 3  # Standard deviations from normal

    def detect_failed_login_patterns(self, events: List[AuditEvent]) -> List[AnomalyAlert]:
        """Detect suspicious failed login patterns."""
        alerts = []

        # Group failed logins by user and time window
        failed_logins = defaultdict(list)
        for event in events:
            if event.event_type == EventType.AUTH_FAILED and event.user_id:
                failed_logins[event.user_id].append(event)

        for user_id, user_events in failed_logins.items():
            # Check for rapid failed login attempts
            if len(user_events) >= self._failed_login_threshold:
                # Check if they occurred within a short time window
                user_events.sort(key=lambda e: e.timestamp)
                time_window = timedelta(hours=1)

                for i in range(len(user_events) - self._failed_login_threshold + 1):
                    window_events = user_events[i:i + self._failed_login_threshold]
                    if (window_events[-1].timestamp - window_events[0].timestamp) <= time_window:
                        # Potential brute force attack
                        alert = AnomalyAlert(
                            alert_id=f"brute_force_{user_id}_{int(window_events[0].timestamp.timestamp())}",
                            alert_type="brute_force_attack",
                            severity="high",
                            description=f"Multiple failed login attempts for user {user_id}",
                            detected_at=datetime.now(timezone.utc),
                            affected_user=user_id,
                            confidence=0.8,
                            evidence=[e.event_id for e in window_events],
                            recommended_actions=[
                                "Lock user account temporarily",
                                "Investigate source IP addresses",
                                "Review authentication logs",
                                "Consider implementing account lockout policies"
                            ]
                        )
                        alerts.append(alert)
                        break

        return alerts

    def detect_privilege_escalation(self, events: List[AuditEvent]) -> List[AnomalyAlert]:
        """Detect potential privilege escalation attempts."""
        alerts = []

        # Group events by user and look for permission changes
        user_events = defaultdict(list)
        for event in events:
            if event.user_id and event.event_type in [
                EventType.PERMISSION_GRANTED,
                EventType.USER_MODIFIED,
                EventType.ACCESS_DENIED
            ]:
                user_events[event.user_id].append(event)

        for user_id, user_events in user_events.items():
            user_events.sort(key=lambda e: e.timestamp)

            # Look for rapid permission changes or denied access followed by escalation
            for i in range(len(user_events) - 1):
                current_event = user_events[i]
                next_event = user_events[i + 1]

                time_diff = next_event.timestamp - current_event.timestamp
                if time_diff <= self._privilege_escalation_window:
                    if (current_event.event_type == EventType.ACCESS_DENIED and
                        next_event.event_type == EventType.PERMISSION_GRANTED):

                        alert = AnomalyAlert(
                            alert_id=f"privilege_escalation_{user_id}_{int(current_event.timestamp.timestamp())}",
                            alert_type="privilege_escalation",
                            severity="critical",
                            description=f"Rapid privilege escalation for user {user_id}",
                            detected_at=datetime.now(timezone.utc),
                            affected_user=user_id,
                            confidence=0.7,
                            evidence=[current_event.event_id, next_event.event_id],
                            recommended_actions=[
                                "Review permission changes immediately",
                                "Audit user's recent activities",
                                "Check for unauthorized access",
                                "Investigate administrative actions"
                            ]
                        )
                        alerts.append(alert)

        return alerts

    def detect_unusual_api_access(self, events: List[AuditEvent]) -> List[AnomalyAlert]:
        """Detect unusual API access patterns."""
        alerts = []

        # Analyze API access patterns by user
        api_events = [e for e in events if e.event_type == EventType.API_REQUEST]
        user_api_counts = Counter(e.user_id for e in api_events if e.user_id)

        if len(user_api_counts) < 3:  # Need enough users for statistical analysis
            return alerts

        # Calculate statistics
        counts = list(user_api_counts.values())
        mean_count = statistics.mean(counts)
        stdev_count = statistics.stdev(counts) if len(counts) > 1 else 0

        # Find outliers (users with unusually high API usage)
        threshold = mean_count + (self._unusual_access_threshold * stdev_count)

        for user_id, count in user_api_counts.items():
            if count > threshold and count > self._api_rate_threshold:
                user_events = [e for e in api_events if e.user_id == user_id]

                alert = AnomalyAlert(
                    alert_id=f"unusual_api_access_{user_id}_{int(datetime.now(timezone.utc).timestamp())}",
                    alert_type="unusual_api_access",
                    severity="medium",
                    description=f"Unusually high API usage by user {user_id}: {count} requests",
                    detected_at=datetime.now(timezone.utc),
                    affected_user=user_id,
                    confidence=min(0.9, (count - threshold) / threshold),
                    evidence=[e.event_id for e in user_events[-10:]],  # Last 10 events as evidence
                    recommended_actions=[
                        "Review user's API usage patterns",
                        "Check for automated scripts or bots",
                        "Verify legitimate business use case",
                        "Consider rate limiting if necessary"
                    ]
                )
                alerts.append(alert)

        return alerts

    def detect_after_hours_access(self, events: List[AuditEvent]) -> List[AnomalyAlert]:
        """Detect access outside normal business hours."""
        alerts = []

        # Define business hours (can be configurable)
        business_start = 8  # 8 AM
        business_end = 18   # 6 PM
        business_days = {0, 1, 2, 3, 4}  # Monday to Friday

        suspicious_events = []
        for event in events:
            if event.event_type in [EventType.USER_LOGIN, EventType.API_REQUEST]:
                # Check if event occurred outside business hours
                event_hour = event.timestamp.hour
                event_weekday = event.timestamp.weekday()

                if (event_weekday not in business_days or
                    event_hour < business_start or
                    event_hour >= business_end):
                    suspicious_events.append(event)

        # Group by user and create alerts for significant after-hours activity
        user_after_hours = defaultdict(list)
        for event in suspicious_events:
            if event.user_id:
                user_after_hours[event.user_id].append(event)

        for user_id, user_events in user_after_hours.items():
            if len(user_events) >= 3:  # Threshold for alerting
                alert = AnomalyAlert(
                    alert_id=f"after_hours_access_{user_id}_{int(datetime.now(timezone.utc).timestamp())}",
                    alert_type="after_hours_access",
                    severity="low",
                    description=f"Multiple after-hours access events for user {user_id}",
                    detected_at=datetime.now(timezone.utc),
                    affected_user=user_id,
                    confidence=0.6,
                    evidence=[e.event_id for e in user_events[-5:]],
                    recommended_actions=[
                        "Verify legitimate business need for after-hours access",
                        "Check if user is in different timezone",
                        "Review nature of activities performed",
                        "Consider access time restrictions if needed"
                    ]
                )
                alerts.append(alert)

        return alerts


class AuditAnalyzer:
    """Comprehensive audit trail analyzer with pattern detection and reporting."""

    def __init__(
        self,
        audit_logger: AuditLogger,
        anomaly_detector: Optional[AnomalyDetector] = None,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize audit analyzer."""
        self._audit_logger = audit_logger
        self._anomaly_detector = anomaly_detector or AnomalyDetector()
        self._logger = logger or logging.getLogger("nova_forge.audit.analyzer")

    def analyze_time_period(
        self,
        start_time: datetime,
        end_time: datetime,
        include_anomalies: bool = True
    ) -> Dict[str, Any]:
        """Perform comprehensive analysis of audit events in a time period."""

        # Query events for the time period
        events = self._audit_logger.query_events(
            start_time=start_time,
            end_time=end_time,
            limit=10000  # Adjust based on needs
        )

        analysis = {
            "period": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
                "duration_hours": (end_time - start_time).total_seconds() / 3600
            },
            "summary": self._generate_summary(events),
            "patterns": self._detect_patterns(events),
            "user_activity": self._analyze_user_activity(events),
            "security_events": self._analyze_security_events(events),
            "api_usage": self._analyze_api_usage(events),
        }

        if include_anomalies:
            analysis["anomalies"] = self._detect_anomalies(events)

        return analysis

    def _generate_summary(self, events: List[AuditEvent]) -> Dict[str, Any]:
        """Generate summary statistics for events."""
        if not events:
            return {"total_events": 0}

        event_types = Counter(e.event_type.value for e in events)
        levels = Counter(e.level.value for e in events)
        outcomes = Counter(e.outcome for e in events)
        unique_users = len(set(e.user_id for e in events if e.user_id))

        return {
            "total_events": len(events),
            "unique_users": unique_users,
            "event_types": dict(event_types.most_common(10)),
            "levels": dict(levels),
            "outcomes": dict(outcomes),
            "time_range": {
                "first_event": min(e.timestamp for e in events).isoformat(),
                "last_event": max(e.timestamp for e in events).isoformat()
            }
        }

    def _detect_patterns(self, events: List[AuditEvent]) -> List[Dict[str, Any]]:
        """Detect patterns in audit events."""
        patterns = []

        # Pattern: Repeated resource access
        resource_access = defaultdict(list)
        for event in events:
            if event.resource and event.event_type == EventType.API_REQUEST:
                resource_access[event.resource].append(event)

        for resource, resource_events in resource_access.items():
            if len(resource_events) >= 10:  # Threshold for pattern detection
                pattern = {
                    "type": "repeated_resource_access",
                    "resource": resource,
                    "occurrences": len(resource_events),
                    "unique_users": len(set(e.user_id for e in resource_events if e.user_id)),
                    "time_span": (
                        max(e.timestamp for e in resource_events) -
                        min(e.timestamp for e in resource_events)
                    ).total_seconds() / 3600,
                    "confidence": min(1.0, len(resource_events) / 100)
                }
                patterns.append(pattern)

        return patterns

    def _analyze_user_activity(self, events: List[AuditEvent]) -> Dict[str, Any]:
        """Analyze user activity patterns."""
        user_events = defaultdict(list)
        for event in events:
            if event.user_id:
                user_events[event.user_id].append(event)

        activity_analysis = {
            "total_users": len(user_events),
            "most_active_users": [],
            "user_patterns": {}
        }

        # Find most active users
        user_activity_counts = {
            user_id: len(user_events_list)
            for user_id, user_events_list in user_events.items()
        }

        most_active = sorted(
            user_activity_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:10]

        activity_analysis["most_active_users"] = [
            {"user_id": user_id, "event_count": count}
            for user_id, count in most_active
        ]

        return activity_analysis

    def _analyze_security_events(self, events: List[AuditEvent]) -> Dict[str, Any]:
        """Analyze security-related events."""
        security_events = [
            e for e in events
            if "security" in e.security_labels or e.event_type in [
                EventType.AUTH_FAILED,
                EventType.ACCESS_DENIED,
                EventType.SECURITY_VIOLATION,
                EventType.SUSPICIOUS_ACTIVITY
            ]
        ]

        if not security_events:
            return {"total_security_events": 0}

        security_types = Counter(e.event_type.value for e in security_events)
        failed_auth_users = [
            e.user_id for e in security_events
            if e.event_type == EventType.AUTH_FAILED and e.user_id
        ]

        return {
            "total_security_events": len(security_events),
            "security_event_types": dict(security_types),
            "failed_auth_attempts": len([
                e for e in security_events
                if e.event_type == EventType.AUTH_FAILED
            ]),
            "unique_users_with_failures": len(set(failed_auth_users)),
            "access_denied_count": len([
                e for e in security_events
                if e.event_type == EventType.ACCESS_DENIED
            ])
        }

    def _analyze_api_usage(self, events: List[AuditEvent]) -> Dict[str, Any]:
        """Analyze API usage patterns."""
        api_events = [e for e in events if e.event_type == EventType.API_REQUEST]

        if not api_events:
            return {"total_api_requests": 0}

        # Analyze HTTP methods
        methods = Counter(
            e.details.get("method", "UNKNOWN")
            for e in api_events if e.details
        )

        # Analyze status codes
        status_codes = Counter(
            e.details.get("status_code", 0)
            for e in api_events if e.details
        )

        # Analyze endpoints
        endpoints = Counter(
            e.details.get("path", "unknown")
            for e in api_events if e.details
        )

        return {
            "total_api_requests": len(api_events),
            "http_methods": dict(methods),
            "status_codes": dict(status_codes),
            "top_endpoints": dict(endpoints.most_common(10)),
            "error_rate": len([
                e for e in api_events
                if e.details and e.details.get("status_code", 0) >= 400
            ]) / len(api_events) if api_events else 0
        }

    def _detect_anomalies(self, events: List[AuditEvent]) -> List[Dict[str, Any]]:
        """Detect anomalies in the event stream."""
        anomalies = []

        # Detect various types of anomalies
        anomaly_methods = [
            self._anomaly_detector.detect_failed_login_patterns,
            self._anomaly_detector.detect_privilege_escalation,
            self._anomaly_detector.detect_unusual_api_access,
            self._anomaly_detector.detect_after_hours_access,
        ]

        for method in anomaly_methods:
            try:
                detected_anomalies = method(events)
                for anomaly in detected_anomalies:
                    anomalies.append({
                        "alert_id": anomaly.alert_id,
                        "type": anomaly.alert_type,
                        "severity": anomaly.severity,
                        "description": anomaly.description,
                        "confidence": anomaly.confidence,
                        "affected_user": anomaly.affected_user,
                        "evidence_count": len(anomaly.evidence),
                        "recommended_actions": anomaly.recommended_actions
                    })
            except Exception as e:
                self._logger.error("Error in anomaly detection method %s: %s", method.__name__, e)

        return anomalies


__all__ = ["AuditAnalyzer", "AuditPattern", "AnomalyDetector", "AnomalyAlert"]