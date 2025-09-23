"""
Security Threat Detector

ML-based security threat detection for Nova Forge infrastructure.
Detects anomalous behavior patterns, attack signatures, and potential
security breaches using advanced machine learning techniques.

Author: Nova Forge ML Engineering Team
"""

import logging
import numpy as np
import pandas as pd
import re
import hashlib
from typing import Dict, List, Optional, Tuple, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import defaultdict, deque
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler


@dataclass
class SecurityEvent:
    """Security event data container."""
    timestamp: datetime
    event_type: str  # 'login', 'api_call', 'file_access', 'network', 'error'
    source_ip: str
    user_id: Optional[str]
    endpoint: Optional[str]
    user_agent: Optional[str]
    payload_size: int
    response_code: int
    duration: float
    headers: Optional[Dict[str, str]] = None
    payload_hash: Optional[str] = None


@dataclass
class ThreatDetectionResult:
    """Threat detection result container."""
    timestamp: datetime
    threat_type: str  # 'brute_force', 'injection', 'anomalous_behavior', 'data_exfiltration'
    severity: str  # 'low', 'medium', 'high', 'critical'
    confidence: float
    source_ip: str
    affected_user: Optional[str]
    indicators: List[str]
    evidence: Dict[str, Any]
    recommended_action: str


class SecurityThreatDetector:
    """
    Advanced security threat detection system using ML algorithms
    to identify potential security breaches and attack patterns.

    Features:
    - Behavioral anomaly detection
    - Attack pattern recognition
    - Brute force detection
    - Injection attack detection
    - Data exfiltration detection
    - Adaptive threat learning
    """

    def __init__(self,
                 time_window: int = 3600,  # 1 hour
                 max_events: int = 10000,
                 sensitivity: float = 0.95):
        """
        Initialize security threat detector.

        Args:
            time_window: Time window for behavioral analysis (seconds)
            max_events: Maximum events to keep in memory
            sensitivity: Detection sensitivity (0.0-1.0)
        """
        self.time_window = time_window
        self.max_events = max_events
        self.sensitivity = sensitivity

        # Event storage
        self.security_events = deque(maxlen=max_events)
        self.user_behaviors = defaultdict(list)
        self.ip_behaviors = defaultdict(list)

        # ML Models
        self.behavior_detector = IsolationForest(
            contamination=(1.0 - sensitivity),
            random_state=42
        )
        self.payload_vectorizer = TfidfVectorizer(
            max_features=1000,
            ngram_range=(1, 3),
            stop_words='english'
        )

        # Threat signatures
        self.injection_patterns = self._initialize_injection_patterns()
        self.suspicious_agents = self._initialize_suspicious_agents()

        # Scalers and processors
        self.scaler = StandardScaler()

        # Behavioral baselines
        self.user_baselines = {}
        self.ip_baselines = {}

        # Attack counters
        self.attack_counters = defaultdict(lambda: defaultdict(int))

        # Logger
        self.logger = logging.getLogger(__name__)

    def _initialize_injection_patterns(self) -> List[re.Pattern]:
        """Initialize SQL injection and XSS patterns."""
        patterns = [
            # SQL Injection patterns
            re.compile(r"(\b(union|select|insert|delete|update|drop|create|alter)\b)", re.IGNORECASE),
            re.compile(r"(\b(or|and)\s+\w+\s*=\s*\w+)", re.IGNORECASE),
            re.compile(r"(\'\s*(or|and)\s*\'\w*\'\s*=\s*\'\w*)", re.IGNORECASE),
            re.compile(r"(\-\-|\#|\/\*|\*\/)", re.IGNORECASE),

            # XSS patterns
            re.compile(r"(<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>)", re.IGNORECASE),
            re.compile(r"(javascript:|vbscript:|onload=|onerror=|onclick=)", re.IGNORECASE),
            re.compile(r"(<iframe|<object|<embed|<applet)", re.IGNORECASE),

            # Command injection patterns
            re.compile(r"(\||;|&|\$\(|\`)", re.IGNORECASE),
            re.compile(r"(\beval\b|\bexec\b|\bsystem\b)", re.IGNORECASE),

            # Path traversal patterns
            re.compile(r"(\.\.\/|\.\.\\|%2e%2e%2f|%2e%2e%5c)", re.IGNORECASE),
        ]
        return patterns

    def _initialize_suspicious_agents(self) -> Set[str]:
        """Initialize suspicious user agent patterns."""
        return {
            'sqlmap', 'nikto', 'burp', 'nessus', 'acunetix',
            'vega', 'w3af', 'skipfish', 'webscarab', 'paros',
            'bot', 'crawler', 'spider', 'scraper'
        }

    def add_security_event(self, event: SecurityEvent) -> Optional[ThreatDetectionResult]:
        """
        Add security event and analyze for threats.

        Args:
            event: Security event to analyze

        Returns:
            ThreatDetectionResult if threat detected, None otherwise
        """
        try:
            # Add to events
            self.security_events.append(event)

            # Update behavioral tracking
            self._update_behavioral_tracking(event)

            # Perform threat detection
            threats = self._detect_threats(event)

            # Return most severe threat if any
            if threats:
                return max(threats, key=lambda t: self._severity_score(t.severity))

            return None

        except Exception as e:
            self.logger.error(f"Error processing security event: {e}")
            return None

    def _update_behavioral_tracking(self, event: SecurityEvent):
        """Update behavioral tracking for users and IPs."""
        current_time = event.timestamp

        # Clean old events (outside time window)
        cutoff_time = current_time - timedelta(seconds=self.time_window)

        # Update user behavior
        if event.user_id:
            self.user_behaviors[event.user_id] = [
                e for e in self.user_behaviors[event.user_id]
                if e.timestamp > cutoff_time
            ]
            self.user_behaviors[event.user_id].append(event)

        # Update IP behavior
        self.ip_behaviors[event.source_ip] = [
            e for e in self.ip_behaviors[event.source_ip]
            if e.timestamp > cutoff_time
        ]
        self.ip_behaviors[event.source_ip].append(event)

    def _detect_threats(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Detect all potential threats from the current event."""
        threats = []

        # Brute force detection
        brute_force_threats = self._detect_brute_force(event)
        threats.extend(brute_force_threats)

        # Injection attack detection
        injection_threats = self._detect_injection_attacks(event)
        threats.extend(injection_threats)

        # Behavioral anomaly detection
        behavioral_threats = self._detect_behavioral_anomalies(event)
        threats.extend(behavioral_threats)

        # Data exfiltration detection
        exfiltration_threats = self._detect_data_exfiltration(event)
        threats.extend(exfiltration_threats)

        # Suspicious agent detection
        agent_threats = self._detect_suspicious_agents(event)
        threats.extend(agent_threats)

        return threats

    def _detect_brute_force(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Detect brute force attacks."""
        threats = []

        if event.event_type != 'login' or event.response_code == 200:
            return threats

        try:
            # Count failed login attempts from this IP
            ip_events = self.ip_behaviors[event.source_ip]
            failed_logins = [
                e for e in ip_events
                if e.event_type == 'login' and e.response_code in [401, 403]
            ]

            # Brute force thresholds
            if len(failed_logins) >= 10:  # 10 failed attempts
                severity = 'high' if len(failed_logins) >= 20 else 'medium'
                confidence = min(1.0, len(failed_logins) / 30.0)

                threats.append(ThreatDetectionResult(
                    timestamp=event.timestamp,
                    threat_type='brute_force',
                    severity=severity,
                    confidence=confidence,
                    source_ip=event.source_ip,
                    affected_user=event.user_id,
                    indicators=[
                        f"{len(failed_logins)} failed login attempts",
                        f"Time window: {self.time_window} seconds"
                    ],
                    evidence={
                        'failed_attempts': len(failed_logins),
                        'time_window': self.time_window,
                        'target_users': list(set(e.user_id for e in failed_logins if e.user_id))
                    },
                    recommended_action="Block IP address and investigate user accounts"
                ))

        except Exception as e:
            self.logger.error(f"Error in brute force detection: {e}")

        return threats

    def _detect_injection_attacks(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Detect SQL injection and XSS attacks."""
        threats = []

        if not event.endpoint:
            return threats

        try:
            # Check URL and headers for injection patterns
            test_strings = [event.endpoint]
            if event.headers:
                test_strings.extend(event.headers.values())

            for test_string in test_strings:
                if not isinstance(test_string, str):
                    continue

                matched_patterns = []
                for pattern in self.injection_patterns:
                    if pattern.search(test_string):
                        matched_patterns.append(pattern.pattern)

                if matched_patterns:
                    severity = 'critical' if len(matched_patterns) >= 3 else 'high'
                    confidence = min(1.0, len(matched_patterns) / 5.0)

                    threats.append(ThreatDetectionResult(
                        timestamp=event.timestamp,
                        threat_type='injection',
                        severity=severity,
                        confidence=confidence,
                        source_ip=event.source_ip,
                        affected_user=event.user_id,
                        indicators=[f"Injection pattern: {p}" for p in matched_patterns],
                        evidence={
                            'matched_patterns': matched_patterns,
                            'test_string': test_string[:200],  # Truncate for logging
                            'endpoint': event.endpoint
                        },
                        recommended_action="Block IP immediately and review application security"
                    ))

        except Exception as e:
            self.logger.error(f"Error in injection detection: {e}")

        return threats

    def _detect_behavioral_anomalies(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Detect behavioral anomalies using ML."""
        threats = []

        try:
            # Need sufficient behavioral data
            if event.user_id and len(self.user_behaviors[event.user_id]) >= 20:
                user_threats = self._analyze_user_behavior(event)
                threats.extend(user_threats)

            if len(self.ip_behaviors[event.source_ip]) >= 20:
                ip_threats = self._analyze_ip_behavior(event)
                threats.extend(ip_threats)

        except Exception as e:
            self.logger.error(f"Error in behavioral anomaly detection: {e}")

        return threats

    def _analyze_user_behavior(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Analyze user behavioral patterns."""
        threats = []

        try:
            user_events = self.user_behaviors[event.user_id]

            # Extract behavioral features
            features = self._extract_user_features(user_events)
            current_features = features[-1:]  # Current event features

            if len(features) >= 20:
                # Fit anomaly detector
                self.behavior_detector.fit(features[:-1])  # Train on historical data
                anomaly_score = self.behavior_detector.decision_function(current_features)[0]
                is_anomaly = self.behavior_detector.predict(current_features)[0] == -1

                if is_anomaly and anomaly_score < -0.3:  # Threshold for anomaly
                    confidence = min(1.0, abs(anomaly_score))
                    severity = self._calculate_anomaly_severity(anomaly_score)

                    threats.append(ThreatDetectionResult(
                        timestamp=event.timestamp,
                        threat_type='anomalous_behavior',
                        severity=severity,
                        confidence=confidence,
                        source_ip=event.source_ip,
                        affected_user=event.user_id,
                        indicators=[
                            "Unusual user behavior pattern detected",
                            f"Anomaly score: {anomaly_score:.3f}"
                        ],
                        evidence={
                            'anomaly_score': anomaly_score,
                            'user_id': event.user_id,
                            'behavior_window': len(user_events)
                        },
                        recommended_action="Monitor user activity and consider additional verification"
                    ))

        except Exception as e:
            self.logger.error(f"Error analyzing user behavior: {e}")

        return threats

    def _analyze_ip_behavior(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Analyze IP behavioral patterns."""
        threats = []

        try:
            ip_events = self.ip_behaviors[event.source_ip]

            # Check for suspicious patterns
            unique_users = len(set(e.user_id for e in ip_events if e.user_id))
            unique_endpoints = len(set(e.endpoint for e in ip_events if e.endpoint))
            error_rate = sum(1 for e in ip_events if e.response_code >= 400) / len(ip_events)

            # Flag suspicious IP behavior
            if unique_users > 10:  # Too many different users
                threats.append(ThreatDetectionResult(
                    timestamp=event.timestamp,
                    threat_type='anomalous_behavior',
                    severity='medium',
                    confidence=min(1.0, unique_users / 20.0),
                    source_ip=event.source_ip,
                    affected_user=None,
                    indicators=[f"IP accessing {unique_users} different user accounts"],
                    evidence={'unique_users': unique_users, 'time_window': self.time_window},
                    recommended_action="Investigate IP for potential account compromise"
                ))

            if unique_endpoints > 50:  # Too many different endpoints
                threats.append(ThreatDetectionResult(
                    timestamp=event.timestamp,
                    threat_type='anomalous_behavior',
                    severity='medium',
                    confidence=min(1.0, unique_endpoints / 100.0),
                    source_ip=event.source_ip,
                    affected_user=event.user_id,
                    indicators=[f"IP scanning {unique_endpoints} different endpoints"],
                    evidence={'unique_endpoints': unique_endpoints},
                    recommended_action="Check for reconnaissance or scanning activity"
                ))

            if error_rate > 0.5:  # High error rate
                threats.append(ThreatDetectionResult(
                    timestamp=event.timestamp,
                    threat_type='anomalous_behavior',
                    severity='low',
                    confidence=error_rate,
                    source_ip=event.source_ip,
                    affected_user=event.user_id,
                    indicators=[f"High error rate: {error_rate:.1%}"],
                    evidence={'error_rate': error_rate, 'total_requests': len(ip_events)},
                    recommended_action="Monitor for potential attack attempts"
                ))

        except Exception as e:
            self.logger.error(f"Error analyzing IP behavior: {e}")

        return threats

    def _detect_data_exfiltration(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Detect potential data exfiltration."""
        threats = []

        try:
            # Check for large data transfers
            if event.payload_size > 10 * 1024 * 1024:  # 10MB threshold
                # Check if this is unusual for this user/IP
                if event.user_id:
                    user_events = self.user_behaviors[event.user_id]
                    avg_payload = np.mean([e.payload_size for e in user_events[:-1]]) if len(user_events) > 1 else 0

                    if event.payload_size > avg_payload * 10:  # 10x larger than usual
                        threats.append(ThreatDetectionResult(
                            timestamp=event.timestamp,
                            threat_type='data_exfiltration',
                            severity='high',
                            confidence=min(1.0, event.payload_size / (100 * 1024 * 1024)),
                            source_ip=event.source_ip,
                            affected_user=event.user_id,
                            indicators=[f"Large data transfer: {event.payload_size / 1024 / 1024:.1f}MB"],
                            evidence={
                                'payload_size': event.payload_size,
                                'avg_user_payload': avg_payload,
                                'size_ratio': event.payload_size / (avg_payload + 1)
                            },
                            recommended_action="Investigate data access patterns and file transfers"
                        ))

        except Exception as e:
            self.logger.error(f"Error in data exfiltration detection: {e}")

        return threats

    def _detect_suspicious_agents(self, event: SecurityEvent) -> List[ThreatDetectionResult]:
        """Detect suspicious user agents."""
        threats = []

        if not event.user_agent:
            return threats

        try:
            user_agent = event.user_agent.lower()

            for suspicious_agent in self.suspicious_agents:
                if suspicious_agent in user_agent:
                    threats.append(ThreatDetectionResult(
                        timestamp=event.timestamp,
                        threat_type='anomalous_behavior',
                        severity='medium',
                        confidence=0.8,
                        source_ip=event.source_ip,
                        affected_user=event.user_id,
                        indicators=[f"Suspicious user agent: {suspicious_agent}"],
                        evidence={'user_agent': event.user_agent},
                        recommended_action="Block suspicious user agent and investigate activity"
                    ))

        except Exception as e:
            self.logger.error(f"Error in suspicious agent detection: {e}")

        return threats

    def _extract_user_features(self, events: List[SecurityEvent]) -> np.ndarray:
        """Extract behavioral features for a user."""
        if not events:
            return np.array([])

        features = []
        for i, event in enumerate(events):
            # Time-based features
            hour = event.timestamp.hour
            day_of_week = event.timestamp.weekday()

            # Behavioral features
            request_size = event.payload_size
            response_time = event.duration
            is_error = 1 if event.response_code >= 400 else 0

            # Sequence features (if not first event)
            time_since_last = 0
            if i > 0:
                time_since_last = (event.timestamp - events[i-1].timestamp).total_seconds()

            feature_vector = [
                hour, day_of_week, request_size, response_time,
                is_error, time_since_last
            ]

            features.append(feature_vector)

        return np.array(features)

    def _calculate_anomaly_severity(self, anomaly_score: float) -> str:
        """Calculate severity based on anomaly score."""
        abs_score = abs(anomaly_score)
        if abs_score > 0.8:
            return 'critical'
        elif abs_score > 0.6:
            return 'high'
        elif abs_score > 0.4:
            return 'medium'
        else:
            return 'low'

    def _severity_score(self, severity: str) -> int:
        """Convert severity to numeric score for comparison."""
        scores = {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}
        return scores.get(severity, 0)

    def get_security_summary(self) -> Dict[str, Any]:
        """Get comprehensive security analysis summary."""
        current_time = datetime.now()
        cutoff_time = current_time - timedelta(seconds=self.time_window)

        # Recent events analysis
        recent_events = [e for e in self.security_events if e.timestamp > cutoff_time]

        if not recent_events:
            return {"status": "no_recent_activity", "window_seconds": self.time_window}

        # Calculate statistics
        unique_ips = len(set(e.source_ip for e in recent_events))
        unique_users = len(set(e.user_id for e in recent_events if e.user_id))
        error_rate = sum(1 for e in recent_events if e.response_code >= 400) / len(recent_events)
        avg_payload_size = np.mean([e.payload_size for e in recent_events])

        return {
            "status": "active",
            "window_seconds": self.time_window,
            "recent_events": len(recent_events),
            "unique_ips": unique_ips,
            "unique_users": unique_users,
            "error_rate": error_rate,
            "avg_payload_size": avg_payload_size,
            "top_ips": self._get_top_active_ips(recent_events),
            "event_types": self._get_event_type_distribution(recent_events),
            "threat_indicators": {
                "high_error_rate": error_rate > 0.1,
                "many_unique_ips": unique_ips > 100,
                "large_payloads": avg_payload_size > 1024 * 1024
            }
        }

    def _get_top_active_ips(self, events: List[SecurityEvent], top_n: int = 10) -> List[Dict[str, Any]]:
        """Get top active IP addresses."""
        ip_counts = defaultdict(int)
        for event in events:
            ip_counts[event.source_ip] += 1

        top_ips = sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)[:top_n]
        return [{"ip": ip, "count": count} for ip, count in top_ips]

    def _get_event_type_distribution(self, events: List[SecurityEvent]) -> Dict[str, int]:
        """Get distribution of event types."""
        type_counts = defaultdict(int)
        for event in events:
            type_counts[event.event_type] += 1
        return dict(type_counts)