"""
Error Metrics Collection for Nova Forge

Tracks error rates, error types, and failure patterns for agent connectors
with detailed categorization and trend analysis.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from collections import defaultdict, deque, Counter
import threading
import json

logger = logging.getLogger(__name__)


@dataclass
class ErrorData:
    """Error metrics data for a connector."""
    connector_id: str

    # Basic error counts
    total_errors: int = 0
    total_requests: int = 0
    error_rate: float = 0.0

    # Error categorization
    client_errors: int = 0  # 4xx-like errors
    server_errors: int = 0  # 5xx-like errors
    network_errors: int = 0
    timeout_errors: int = 0
    authentication_errors: int = 0
    rate_limit_errors: int = 0
    unknown_errors: int = 0

    # Time-based metrics
    errors_last_hour: int = 0
    errors_last_day: int = 0
    recent_error_rate: float = 0.0  # Error rate in recent window

    # Error bursts and patterns
    consecutive_errors: int = 0
    max_consecutive_errors: int = 0
    error_burst_count: int = 0  # Number of error bursts detected

    # Recovery metrics
    mean_time_to_recovery: float = 0.0  # Average time to recover from errors
    last_error_time: Optional[datetime] = None
    last_recovery_time: Optional[datetime] = None

    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert error data to dictionary."""
        return {
            "connector_id": self.connector_id,
            "total_errors": self.total_errors,
            "total_requests": self.total_requests,
            "error_rate": self.error_rate,
            "client_errors": self.client_errors,
            "server_errors": self.server_errors,
            "network_errors": self.network_errors,
            "timeout_errors": self.timeout_errors,
            "authentication_errors": self.authentication_errors,
            "rate_limit_errors": self.rate_limit_errors,
            "unknown_errors": self.unknown_errors,
            "errors_last_hour": self.errors_last_hour,
            "errors_last_day": self.errors_last_day,
            "recent_error_rate": self.recent_error_rate,
            "consecutive_errors": self.consecutive_errors,
            "max_consecutive_errors": self.max_consecutive_errors,
            "error_burst_count": self.error_burst_count,
            "mean_time_to_recovery": self.mean_time_to_recovery,
            "last_error_time": self.last_error_time.isoformat() if self.last_error_time else None,
            "last_recovery_time": self.last_recovery_time.isoformat() if self.last_recovery_time else None,
            "metadata": self.metadata
        }


@dataclass
class ErrorEvent:
    """Represents an error event."""
    connector_id: str
    error_type: str
    error_category: str
    error_message: str
    timestamp: datetime
    request_duration_ms: Optional[float] = None
    status_code: Optional[int] = None
    retry_count: int = 0
    recoverable: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert error event to dictionary."""
        return {
            "connector_id": self.connector_id,
            "error_type": self.error_type,
            "error_category": self.error_category,
            "error_message": self.error_message,
            "timestamp": self.timestamp.isoformat(),
            "request_duration_ms": self.request_duration_ms,
            "status_code": self.status_code,
            "retry_count": self.retry_count,
            "recoverable": self.recoverable,
            "metadata": self.metadata
        }


class ErrorMetrics:
    """
    Collects and analyzes error metrics for agent connectors.

    Features:
    - Error categorization and classification
    - Error rate and trend tracking
    - Error burst detection
    - Recovery time analysis
    - Pattern recognition
    """

    def __init__(
        self,
        window_size: int = 1000,
        retention_period: timedelta = timedelta(hours=24),
        burst_threshold: int = 5,  # Errors within burst window
        burst_window_minutes: int = 5
    ):
        self.window_size = window_size
        self.retention_period = retention_period
        self.burst_threshold = burst_threshold
        self.burst_window_minutes = burst_window_minutes

        self._metrics: Dict[str, ErrorData] = {}
        self._error_events: Dict[str, deque] = defaultdict(lambda: deque(maxlen=window_size))
        self._all_error_events: deque = deque(maxlen=window_size * 10)

        # Request tracking for error rate calculation
        self._request_counts: Dict[str, int] = defaultdict(int)
        self._success_counts: Dict[str, int] = defaultdict(int)

        # Error pattern tracking
        self._error_patterns: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._recovery_times: Dict[str, List[float]] = defaultdict(list)

        # Hourly aggregates
        self._hourly_aggregates: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(lambda: defaultdict(dict))

        self._lock = threading.RLock()

        logger.info("Error metrics collector initialized")

    def register_connector(self, connector_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Register a connector for error tracking."""
        with self._lock:
            if connector_id not in self._metrics:
                self._metrics[connector_id] = ErrorData(
                    connector_id=connector_id,
                    metadata=metadata or {}
                )

                logger.info(f"Registered connector for error metrics: {connector_id}")

    def unregister_connector(self, connector_id: str) -> None:
        """Unregister a connector from error tracking."""
        with self._lock:
            self._metrics.pop(connector_id, None)
            self._error_events.pop(connector_id, None)
            self._request_counts.pop(connector_id, None)
            self._success_counts.pop(connector_id, None)
            self._error_patterns.pop(connector_id, None)
            self._recovery_times.pop(connector_id, None)
            self._hourly_aggregates.pop(connector_id, None)

            logger.info(f"Unregistered connector from error metrics: {connector_id}")

    def record_request(self, connector_id: str, success: bool = True) -> None:
        """Record a request (success or failure) for error rate calculation."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            self._request_counts[connector_id] += 1
            if success:
                self._success_counts[connector_id] += 1

            # Update metrics
            self._update_connector_metrics(connector_id)

    def record_error(
        self,
        connector_id: str,
        error_type: str,
        error_message: str,
        status_code: Optional[int] = None,
        request_duration_ms: Optional[float] = None,
        retry_count: int = 0,
        recoverable: bool = True,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record an error event."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            # Categorize the error
            error_category = self._categorize_error(error_type, status_code, error_message)

            # Create error event
            error_event = ErrorEvent(
                connector_id=connector_id,
                error_type=error_type,
                error_category=error_category,
                error_message=error_message,
                timestamp=datetime.now(),
                request_duration_ms=request_duration_ms,
                status_code=status_code,
                retry_count=retry_count,
                recoverable=recoverable,
                metadata=metadata or {}
            )

            # Store error event
            self._error_events[connector_id].append(error_event)
            self._all_error_events.append(error_event)

            # Record the request as failed
            self.record_request(connector_id, success=False)

            # Update error patterns
            self._update_error_patterns(error_event)

            # Update hourly aggregates
            self._update_hourly_aggregates(error_event)

            # Update metrics
            self._update_connector_metrics(connector_id)

            # Check for error bursts
            self._check_error_burst(connector_id)

    def record_recovery(self, connector_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Record a recovery from error state."""
        with self._lock:
            if connector_id not in self._metrics:
                return

            metrics = self._metrics[connector_id]
            current_time = datetime.now()

            # Calculate recovery time if we have a last error time
            if metrics.last_error_time:
                recovery_time_seconds = (current_time - metrics.last_error_time).total_seconds()
                self._recovery_times[connector_id].append(recovery_time_seconds)

                # Keep only recent recovery times
                if len(self._recovery_times[connector_id]) > 100:
                    self._recovery_times[connector_id] = self._recovery_times[connector_id][-100:]

                # Update mean time to recovery
                if self._recovery_times[connector_id]:
                    metrics.mean_time_to_recovery = sum(self._recovery_times[connector_id]) / len(self._recovery_times[connector_id])

            # Reset consecutive errors
            metrics.consecutive_errors = 0
            metrics.last_recovery_time = current_time

    def _categorize_error(self, error_type: str, status_code: Optional[int], error_message: str) -> str:
        """Categorize an error based on type, status code, and message."""
        error_type_lower = error_type.lower()
        error_message_lower = error_message.lower()

        # Check for specific error patterns
        if "timeout" in error_type_lower or "timeout" in error_message_lower:
            return "timeout"
        elif "network" in error_type_lower or "connection" in error_message_lower:
            return "network"
        elif "auth" in error_type_lower or "unauthorized" in error_message_lower:
            return "authentication"
        elif "rate" in error_message_lower and "limit" in error_message_lower:
            return "rate_limit"

        # Check status code patterns
        if status_code:
            if 400 <= status_code < 500:
                if status_code == 401 or status_code == 403:
                    return "authentication"
                elif status_code == 429:
                    return "rate_limit"
                else:
                    return "client_error"
            elif 500 <= status_code < 600:
                return "server_error"

        return "unknown"

    def _update_connector_metrics(self, connector_id: str) -> None:
        """Update calculated metrics for a connector."""
        metrics = self._metrics[connector_id]
        error_events = list(self._error_events[connector_id])

        # Basic counts
        metrics.total_requests = self._request_counts[connector_id]
        metrics.total_errors = len(error_events)

        # Error rate
        if metrics.total_requests > 0:
            metrics.error_rate = metrics.total_errors / metrics.total_requests
        else:
            metrics.error_rate = 0.0

        # Categorized error counts
        metrics.client_errors = sum(1 for e in error_events if e.error_category == "client_error")
        metrics.server_errors = sum(1 for e in error_events if e.error_category == "server_error")
        metrics.network_errors = sum(1 for e in error_events if e.error_category == "network")
        metrics.timeout_errors = sum(1 for e in error_events if e.error_category == "timeout")
        metrics.authentication_errors = sum(1 for e in error_events if e.error_category == "authentication")
        metrics.rate_limit_errors = sum(1 for e in error_events if e.error_category == "rate_limit")
        metrics.unknown_errors = sum(1 for e in error_events if e.error_category == "unknown")

        # Time-based metrics
        now = datetime.now()
        hour_ago = now - timedelta(hours=1)
        day_ago = now - timedelta(days=1)

        metrics.errors_last_hour = sum(1 for e in error_events if e.timestamp >= hour_ago)
        metrics.errors_last_day = sum(1 for e in error_events if e.timestamp >= day_ago)

        # Recent error rate (last hour)
        recent_requests = sum(1 for _ in range(max(0, self._request_counts[connector_id] - 100), self._request_counts[connector_id]))
        if recent_requests > 0:
            metrics.recent_error_rate = metrics.errors_last_hour / recent_requests
        else:
            metrics.recent_error_rate = 0.0

        # Consecutive errors
        if error_events:
            metrics.last_error_time = error_events[-1].timestamp

            # Count consecutive errors from the end
            consecutive = 0
            for event in reversed(error_events):
                consecutive += 1
                # This is simplified - in practice you'd check against successful requests
                # For now, assume any error increments consecutive count
            metrics.consecutive_errors = min(consecutive, 10)  # Cap at reasonable number

        # Update max consecutive errors
        metrics.max_consecutive_errors = max(metrics.max_consecutive_errors, metrics.consecutive_errors)

    def _update_error_patterns(self, error_event: ErrorEvent) -> None:
        """Update error pattern tracking."""
        connector_id = error_event.connector_id
        pattern_key = f"{error_event.error_category}:{error_event.error_type}"
        self._error_patterns[connector_id][pattern_key] += 1

    def _update_hourly_aggregates(self, error_event: ErrorEvent) -> None:
        """Update hourly error aggregates."""
        hour_key = error_event.timestamp.strftime("%Y-%m-%d-%H")
        connector_id = error_event.connector_id

        if hour_key not in self._hourly_aggregates[connector_id]:
            self._hourly_aggregates[connector_id][hour_key] = {
                "total_errors": 0,
                "error_categories": defaultdict(int),
                "error_types": defaultdict(int),
                "status_codes": defaultdict(int)
            }

        hour_data = self._hourly_aggregates[connector_id][hour_key]
        hour_data["total_errors"] += 1
        hour_data["error_categories"][error_event.error_category] += 1
        hour_data["error_types"][error_event.error_type] += 1

        if error_event.status_code:
            hour_data["status_codes"][str(error_event.status_code)] += 1

    def _check_error_burst(self, connector_id: str) -> None:
        """Check if an error burst is occurring."""
        error_events = list(self._error_events[connector_id])
        now = datetime.now()
        burst_window_start = now - timedelta(minutes=self.burst_window_minutes)

        # Count errors in burst window
        recent_errors = [e for e in error_events if e.timestamp >= burst_window_start]

        if len(recent_errors) >= self.burst_threshold:
            metrics = self._metrics[connector_id]
            metrics.error_burst_count += 1

            logger.warning(f"Error burst detected for connector {connector_id}: "
                         f"{len(recent_errors)} errors in {self.burst_window_minutes} minutes")

    def get_connector_errors(self, connector_id: str) -> Optional[ErrorData]:
        """Get current error metrics for a connector."""
        with self._lock:
            return self._metrics.get(connector_id)

    def get_all_error_metrics(self) -> Dict[str, ErrorData]:
        """Get error metrics for all connectors."""
        with self._lock:
            return dict(self._metrics)

    def get_error_distribution(self, connector_id: str) -> Dict[str, int]:
        """Get error distribution by category for a connector."""
        with self._lock:
            if connector_id not in self._error_events:
                return {}

            error_events = list(self._error_events[connector_id])
            distribution = defaultdict(int)

            for event in error_events:
                distribution[event.error_category] += 1

            return dict(distribution)

    def get_error_patterns(self, connector_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get most common error patterns for a connector."""
        with self._lock:
            if connector_id not in self._error_patterns:
                return []

            patterns = self._error_patterns[connector_id]
            sorted_patterns = sorted(patterns.items(), key=lambda x: x[1], reverse=True)

            return [
                {
                    "pattern": pattern,
                    "count": count,
                    "percentage": (count / max(sum(patterns.values()), 1)) * 100
                }
                for pattern, count in sorted_patterns[:limit]
            ]

    def get_error_trends(self, connector_id: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get error trends over time."""
        with self._lock:
            trends = []
            now = datetime.now()

            for i in range(hours):
                hour_start = now - timedelta(hours=i)
                hour_key = hour_start.strftime("%Y-%m-%d-%H")

                if (connector_id in self._hourly_aggregates and
                    hour_key in self._hourly_aggregates[connector_id]):
                    hour_data = self._hourly_aggregates[connector_id][hour_key]

                    trends.append({
                        "hour": hour_start.isoformat(),
                        "total_errors": hour_data["total_errors"],
                        "error_categories": dict(hour_data["error_categories"]),
                        "error_types": dict(hour_data["error_types"]),
                        "status_codes": dict(hour_data["status_codes"])
                    })
                else:
                    trends.append({
                        "hour": hour_start.isoformat(),
                        "total_errors": 0,
                        "error_categories": {},
                        "error_types": {},
                        "status_codes": {}
                    })

            return list(reversed(trends))  # Return oldest to newest

    def get_recent_errors(
        self,
        connector_id: Optional[str] = None,
        error_category: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent error events."""
        with self._lock:
            if connector_id:
                error_events = list(self._error_events[connector_id])
            else:
                error_events = list(self._all_error_events)

            # Filter by category if specified
            if error_category:
                error_events = [e for e in error_events if e.error_category == error_category]

            # Sort by timestamp (most recent first) and limit
            error_events.sort(key=lambda e: e.timestamp, reverse=True)
            error_events = error_events[:limit]

            return [event.to_dict() for event in error_events]

    def get_error_summary(self, connector_id: str) -> Dict[str, Any]:
        """Get comprehensive error summary for a connector."""
        with self._lock:
            metrics = self.get_connector_errors(connector_id)
            if not metrics:
                return {}

            # Error severity classification
            error_rate = metrics.error_rate
            if error_rate < 0.01:  # Less than 1%
                severity = "low"
            elif error_rate < 0.05:  # Less than 5%
                severity = "medium"
            elif error_rate < 0.1:  # Less than 10%
                severity = "high"
            else:
                severity = "critical"

            # Recovery health
            recovery_health = "good"
            if metrics.consecutive_errors > 5:
                recovery_health = "poor"
            elif metrics.consecutive_errors > 2:
                recovery_health = "degraded"

            return {
                "connector_id": connector_id,
                "error_severity": severity,
                "recovery_health": recovery_health,
                "current_metrics": metrics.to_dict(),
                "distribution": self.get_error_distribution(connector_id),
                "patterns": self.get_error_patterns(connector_id),
                "recent_errors": self.get_recent_errors(connector_id, limit=10),
                "trends_summary": {
                    "errors_increasing": self._are_errors_increasing(connector_id),
                    "errors_decreasing": self._are_errors_decreasing(connector_id),
                    "stable": metrics.consecutive_errors == 0
                }
            }

    def _are_errors_increasing(self, connector_id: str, hours: int = 6) -> bool:
        """Check if errors are increasing over time."""
        trends = self.get_error_trends(connector_id, hours)
        if len(trends) < 3:
            return False

        recent_errors = sum(t["total_errors"] for t in trends[-3:])
        older_errors = sum(t["total_errors"] for t in trends[:3])

        return recent_errors > older_errors * 1.5  # 50% increase threshold

    def _are_errors_decreasing(self, connector_id: str, hours: int = 6) -> bool:
        """Check if errors are decreasing over time."""
        trends = self.get_error_trends(connector_id, hours)
        if len(trends) < 3:
            return False

        recent_errors = sum(t["total_errors"] for t in trends[-3:])
        older_errors = sum(t["total_errors"] for t in trends[:3])

        return recent_errors < older_errors * 0.5  # 50% decrease threshold

    def clear_connector_errors(self, connector_id: str) -> None:
        """Clear error history for a connector."""
        with self._lock:
            if connector_id in self._error_events:
                self._error_events[connector_id].clear()

            if connector_id in self._error_patterns:
                self._error_patterns[connector_id].clear()

            if connector_id in self._recovery_times:
                self._recovery_times[connector_id].clear()

            if connector_id in self._hourly_aggregates:
                self._hourly_aggregates[connector_id].clear()

            # Reset metrics but keep connector registered
            if connector_id in self._metrics:
                metadata = self._metrics[connector_id].metadata
                self._metrics[connector_id] = ErrorData(
                    connector_id=connector_id,
                    metadata=metadata
                )

            # Reset request counts
            self._request_counts[connector_id] = 0
            self._success_counts[connector_id] = 0

            logger.info(f"Cleared error metrics for connector: {connector_id}")

    def cleanup_old_data(self) -> None:
        """Clean up old error data beyond retention period."""
        with self._lock:
            cutoff_time = datetime.now() - self.retention_period

            # Clean up error events
            for connector_id in list(self._error_events.keys()):
                events = self._error_events[connector_id]
                while events and events[0].timestamp < cutoff_time:
                    events.popleft()

            # Clean up global error events
            while self._all_error_events and self._all_error_events[0].timestamp < cutoff_time:
                self._all_error_events.popleft()

            # Clean up hourly aggregates
            cutoff_hour = cutoff_time.strftime("%Y-%m-%d-%H")
            for connector_id in list(self._hourly_aggregates.keys()):
                hours_to_remove = []
                for hour_key in self._hourly_aggregates[connector_id]:
                    if hour_key < cutoff_hour:
                        hours_to_remove.append(hour_key)

                for hour_key in hours_to_remove:
                    del self._hourly_aggregates[connector_id][hour_key]

                if not self._hourly_aggregates[connector_id]:
                    del self._hourly_aggregates[connector_id]

    def export_metrics(self, connector_id: Optional[str] = None) -> Dict[str, Any]:
        """Export error metrics for analysis or storage."""
        with self._lock:
            if connector_id:
                if connector_id not in self._metrics:
                    return {}

                return {
                    "error_metrics": self._metrics[connector_id].to_dict(),
                    "distribution": self.get_error_distribution(connector_id),
                    "patterns": self.get_error_patterns(connector_id),
                    "trends": self.get_error_trends(connector_id),
                    "summary": self.get_error_summary(connector_id),
                    "recent_errors": self.get_recent_errors(connector_id, limit=100),
                    "export_timestamp": datetime.now().isoformat()
                }
            else:
                return {
                    "all_error_metrics": {
                        conn_id: metrics.to_dict()
                        for conn_id, metrics in self._metrics.items()
                    },
                    "global_summary": {
                        "total_connectors": len(self._metrics),
                        "total_errors": len(self._all_error_events),
                        "global_error_rate": len(self._all_error_events) / max(sum(self._request_counts.values()), 1)
                    },
                    "export_timestamp": datetime.now().isoformat()
                }