"""Comprehensive audit trail logging for Nova Forge operations.

This module provides structured audit logging capabilities with Redis persistence,
event correlation, and security-focused tracking of all system operations.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from redis import Redis

from ..cache.redis_client import RedisManager
from ..cache.event_publisher import BaseEventPublisher, RedisEventPublisher


class EventType(str, Enum):
    """Classification of audit events by type."""

    # Authentication events
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    TOKEN_ISSUED = "token_issued"
    TOKEN_REFRESHED = "token_refreshed"
    AUTH_FAILED = "auth_failed"

    # API access events
    API_REQUEST = "api_request"
    API_RESPONSE = "api_response"
    API_ERROR = "api_error"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"

    # Task and orchestration events
    TASK_CREATED = "task_created"
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    TASK_CANCELLED = "task_cancelled"

    # Connector events
    CONNECTOR_INVOKED = "connector_invoked"
    CONNECTOR_SUCCESS = "connector_success"
    CONNECTOR_FAILURE = "connector_failure"
    CONNECTOR_TIMEOUT = "connector_timeout"

    # Data access events
    DATA_READ = "data_read"
    DATA_WRITE = "data_write"
    DATA_DELETE = "data_delete"
    DATA_EXPORT = "data_export"

    # Administrative events
    CONFIG_CHANGED = "config_changed"
    USER_CREATED = "user_created"
    USER_MODIFIED = "user_modified"
    USER_DELETED = "user_deleted"
    PERMISSION_GRANTED = "permission_granted"
    PERMISSION_REVOKED = "permission_revoked"

    # Security events
    SECURITY_VIOLATION = "security_violation"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    ACCESS_DENIED = "access_denied"
    PRIVILEGE_ESCALATION = "privilege_escalation"

    # System events
    SYSTEM_STARTUP = "system_startup"
    SYSTEM_SHUTDOWN = "system_shutdown"
    SYSTEM_ERROR = "system_error"
    HEALTH_CHECK = "health_check"


class EventLevel(str, Enum):
    """Severity level for audit events."""

    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Structured representation of an audit event."""

    # Core event identification
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: EventType = EventType.API_REQUEST
    level: EventLevel = EventLevel.INFO

    # Source information
    source_ip: Optional[str] = None
    user_agent: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None

    # Event details
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    # Context information
    resource: Optional[str] = None
    action: Optional[str] = None
    outcome: str = "success"

    # Correlation
    correlation_id: Optional[str] = None
    parent_event_id: Optional[str] = None

    # Security context
    security_labels: List[str] = field(default_factory=list)
    compliance_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary for serialization."""
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        data["event_type"] = self.event_type.value
        data["level"] = self.level.value
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuditEvent":
        """Create event from dictionary."""
        data = data.copy()
        if "timestamp" in data and isinstance(data["timestamp"], str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        if "event_type" in data:
            data["event_type"] = EventType(data["event_type"])
        if "level" in data:
            data["level"] = EventLevel(data["level"])
        return cls(**data)


class AuditLogger:
    """Comprehensive audit logging system with Redis persistence and event publishing."""

    def __init__(
        self,
        redis_manager: Optional[RedisManager] = None,
        event_publisher: Optional[BaseEventPublisher] = None,
        *,
        retention_days: int = 90,
        batch_size: int = 100,
        logger_name: str = "nova_forge.audit",
    ):
        """Initialize audit logger.

        Args:
            redis_manager: Redis connection manager for persistence
            event_publisher: Event publisher for real-time notifications
            retention_days: How long to retain audit logs in Redis
            batch_size: Batch size for bulk operations
            logger_name: Name for the internal logger
        """
        self._redis_manager = redis_manager
        self._event_publisher = event_publisher
        self._retention_days = retention_days
        self._batch_size = batch_size
        self._logger = logging.getLogger(logger_name)

        # Redis keys
        self._events_key = "audit:events"
        self._index_key = "audit:index"
        self._stats_key = "audit:stats"

    def log_event(
        self,
        event_type: EventType,
        message: str,
        *,
        level: EventLevel = EventLevel.INFO,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        request_id: Optional[str] = None,
        source_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource: Optional[str] = None,
        action: Optional[str] = None,
        outcome: str = "success",
        details: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        parent_event_id: Optional[str] = None,
        security_labels: Optional[List[str]] = None,
        compliance_tags: Optional[List[str]] = None,
    ) -> AuditEvent:
        """Log an audit event with comprehensive metadata.

        Returns:
            The created AuditEvent instance
        """
        event = AuditEvent(
            event_type=event_type,
            level=level,
            message=message,
            user_id=user_id,
            session_id=session_id,
            request_id=request_id,
            source_ip=source_ip,
            user_agent=user_agent,
            resource=resource,
            action=action,
            outcome=outcome,
            details=details or {},
            correlation_id=correlation_id,
            parent_event_id=parent_event_id,
            security_labels=security_labels or [],
            compliance_tags=compliance_tags or [],
        )

        # Log to standard logger
        self._logger.log(
            self._get_log_level(level),
            "AUDIT: %s - %s [%s] [%s]",
            event_type.value,
            message,
            event.event_id,
            outcome,
            extra={"audit_event": event.to_dict()}
        )

        # Persist to Redis if available
        if self._redis_manager:
            try:
                self._persist_event(event)
            except Exception as e:
                self._logger.error("Failed to persist audit event: %s", e)

        # Publish event if publisher available
        if self._event_publisher:
            try:
                self._event_publisher.publish("audit.events", event.to_dict())
            except Exception as e:
                self._logger.error("Failed to publish audit event: %s", e)

        return event

    def log_authentication(
        self,
        event_type: EventType,
        user_id: str,
        outcome: str,
        *,
        message: Optional[str] = None,
        source_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditEvent:
        """Log authentication-related events."""
        return self.log_event(
            event_type=event_type,
            message=message or f"User {user_id} authentication {outcome}",
            level=EventLevel.WARNING if outcome != "success" else EventLevel.INFO,
            user_id=user_id,
            source_ip=source_ip,
            user_agent=user_agent,
            action="authenticate",
            outcome=outcome,
            details=details,
            security_labels=["authentication"],
            compliance_tags=["access_control"],
        )

    def log_api_access(
        self,
        method: str,
        path: str,
        status_code: int,
        *,
        user_id: Optional[str] = None,
        source_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
        response_time_ms: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditEvent:
        """Log API access events."""
        outcome = "success" if 200 <= status_code < 400 else "failure"
        level = EventLevel.ERROR if status_code >= 500 else EventLevel.INFO

        event_details = {
            "method": method,
            "path": path,
            "status_code": status_code,
            **(details or {})
        }

        if response_time_ms is not None:
            event_details["response_time_ms"] = response_time_ms

        return self.log_event(
            event_type=EventType.API_REQUEST,
            message=f"{method} {path} -> {status_code}",
            level=level,
            user_id=user_id,
            source_ip=source_ip,
            user_agent=user_agent,
            request_id=request_id,
            resource=path,
            action=method.lower(),
            outcome=outcome,
            details=event_details,
            security_labels=["api_access"],
            compliance_tags=["data_access"],
        )

    def log_security_event(
        self,
        event_type: EventType,
        message: str,
        *,
        level: EventLevel = EventLevel.WARNING,
        user_id: Optional[str] = None,
        source_ip: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditEvent:
        """Log security-related events."""
        return self.log_event(
            event_type=event_type,
            message=message,
            level=level,
            user_id=user_id,
            source_ip=source_ip,
            outcome="security_event",
            details=details,
            security_labels=["security"],
            compliance_tags=["security_monitoring"],
        )

    def query_events(
        self,
        *,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        event_types: Optional[List[EventType]] = None,
        user_id: Optional[str] = None,
        outcome: Optional[str] = None,
        limit: int = 100,
    ) -> List[AuditEvent]:
        """Query audit events from Redis storage."""
        if not self._redis_manager:
            return []

        try:
            client = self._redis_manager.get_client()

            # Build query filters
            filters = {}
            if start_time:
                filters["start_time"] = start_time.timestamp()
            if end_time:
                filters["end_time"] = end_time.timestamp()
            if event_types:
                filters["event_types"] = [et.value for et in event_types]
            if user_id:
                filters["user_id"] = user_id
            if outcome:
                filters["outcome"] = outcome

            # Get events from Redis (simplified implementation)
            # In a full implementation, this would use Redis search capabilities
            event_keys = client.lrange(self._events_key, 0, limit - 1)
            events = []

            for key in event_keys:
                try:
                    event_data = client.hgetall(key)
                    if event_data:
                        event_dict = {k.decode() if isinstance(k, bytes) else k:
                                    (v.decode() if isinstance(v, bytes) else v)
                                    for k, v in event_data.items()}
                        if "details" in event_dict:
                            event_dict["details"] = json.loads(event_dict["details"])
                        events.append(AuditEvent.from_dict(event_dict))
                except Exception as e:
                    self._logger.debug("Failed to parse audit event: %s", e)

            return events

        except Exception as e:
            self._logger.error("Failed to query audit events: %s", e)
            return []

    def get_statistics(self) -> Dict[str, Any]:
        """Get audit trail statistics."""
        if not self._redis_manager:
            return {}

        try:
            client = self._redis_manager.get_client()
            stats = client.hgetall(self._stats_key)

            return {
                "total_events": int(stats.get("total_events", 0)),
                "events_last_24h": int(stats.get("events_last_24h", 0)),
                "unique_users": int(stats.get("unique_users", 0)),
                "security_events": int(stats.get("security_events", 0)),
                "failed_authentications": int(stats.get("failed_authentications", 0)),
            }

        except Exception as e:
            self._logger.error("Failed to get audit statistics: %s", e)
            return {}

    def _persist_event(self, event: AuditEvent) -> None:
        """Persist audit event to Redis."""
        client = self._redis_manager.get_client()

        # Store event data
        event_key = f"audit:event:{event.event_id}"
        event_data = event.to_dict()
        event_data["details"] = json.dumps(event_data["details"])

        # Store as hash for efficient querying
        client.hmset(event_key, event_data)

        # Add to events list for ordering
        client.lpush(self._events_key, event_key)

        # Update statistics
        self._update_statistics(client, event)

        # Set expiration for retention
        ttl_seconds = self._retention_days * 24 * 60 * 60
        client.expire(event_key, ttl_seconds)

    def _update_statistics(self, client: Redis, event: AuditEvent) -> None:
        """Update audit statistics."""
        # Increment total events
        client.hincrby(self._stats_key, "total_events", 1)

        # Track unique users
        if event.user_id:
            client.sadd("audit:users", event.user_id)
            unique_users = client.scard("audit:users")
            client.hset(self._stats_key, "unique_users", unique_users)

        # Track security events
        if "security" in event.security_labels:
            client.hincrby(self._stats_key, "security_events", 1)

        # Track authentication failures
        if event.event_type == EventType.AUTH_FAILED:
            client.hincrby(self._stats_key, "failed_authentications", 1)

    def _get_log_level(self, level: EventLevel) -> int:
        """Convert EventLevel to Python logging level."""
        mapping = {
            EventLevel.DEBUG: logging.DEBUG,
            EventLevel.INFO: logging.INFO,
            EventLevel.WARNING: logging.WARNING,
            EventLevel.ERROR: logging.ERROR,
            EventLevel.CRITICAL: logging.CRITICAL,
        }
        return mapping.get(level, logging.INFO)


__all__ = ["AuditLogger", "AuditEvent", "EventType", "EventLevel"]