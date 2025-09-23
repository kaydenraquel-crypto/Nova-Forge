"""
Connection Metrics Collection for Nova Forge

Tracks connection-related metrics for agent connectors including
active connections, connection pools, and throughput statistics.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
import threading

logger = logging.getLogger(__name__)


@dataclass
class ConnectionData:
    """Connection metrics data for a connector."""
    connector_id: str
    active_connections: int = 0
    total_connections: int = 0
    failed_connections: int = 0
    connection_pool_size: int = 0
    connection_pool_active: int = 0
    connection_pool_idle: int = 0
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    last_activity: Optional[datetime] = None
    uptime: timedelta = field(default_factory=lambda: timedelta())
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert connection data to dictionary."""
        return {
            "connector_id": self.connector_id,
            "active_connections": self.active_connections,
            "total_connections": self.total_connections,
            "failed_connections": self.failed_connections,
            "connection_pool_size": self.connection_pool_size,
            "connection_pool_active": self.connection_pool_active,
            "connection_pool_idle": self.connection_pool_idle,
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "bytes_sent": self.bytes_sent,
            "bytes_received": self.bytes_received,
            "last_activity": self.last_activity.isoformat() if self.last_activity else None,
            "uptime_seconds": self.uptime.total_seconds(),
            "success_rate": self.successful_requests / max(self.total_requests, 1),
            "failure_rate": self.failed_requests / max(self.total_requests, 1),
            "metadata": self.metadata
        }


@dataclass
class ConnectionEvent:
    """Represents a connection-related event."""
    connector_id: str
    event_type: str  # "connect", "disconnect", "request", "response", "error"
    timestamp: datetime
    duration_ms: Optional[float] = None
    bytes_transferred: Optional[int] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class ConnectionMetrics:
    """
    Collects and manages connection metrics for agent connectors.

    Features:
    - Real-time connection tracking
    - Connection pool monitoring
    - Request/response statistics
    - Bandwidth tracking
    - Connection event logging
    """

    def __init__(self, retention_period: timedelta = timedelta(hours=24)):
        self.retention_period = retention_period
        self._metrics: Dict[str, ConnectionData] = {}
        self._events: deque = deque(maxlen=10000)
        self._hourly_stats: Dict[str, Dict[str, Any]] = defaultdict(dict)
        self._lock = threading.RLock()

        # Tracking state
        self._connection_start_times: Dict[str, datetime] = {}
        self._request_start_times: Dict[str, Dict[str, datetime]] = defaultdict(dict)

        logger.info("Connection metrics collector initialized")

    def register_connector(self, connector_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Register a connector for metrics collection."""
        with self._lock:
            if connector_id not in self._metrics:
                self._metrics[connector_id] = ConnectionData(
                    connector_id=connector_id,
                    metadata=metadata or {}
                )
                self._connection_start_times[connector_id] = datetime.now()

                logger.info(f"Registered connector for connection metrics: {connector_id}")

    def unregister_connector(self, connector_id: str) -> None:
        """Unregister a connector from metrics collection."""
        with self._lock:
            self._metrics.pop(connector_id, None)
            self._connection_start_times.pop(connector_id, None)
            self._request_start_times.pop(connector_id, None)

            logger.info(f"Unregistered connector from connection metrics: {connector_id}")

    def record_connection_established(
        self,
        connector_id: str,
        connection_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a new connection being established."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            metrics = self._metrics[connector_id]
            metrics.active_connections += 1
            metrics.total_connections += 1
            metrics.last_activity = datetime.now()

            # Record event
            self._record_event(
                connector_id=connector_id,
                event_type="connect",
                metadata={**(metadata or {}), "connection_id": connection_id}
            )

    def record_connection_closed(
        self,
        connector_id: str,
        connection_id: Optional[str] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a connection being closed."""
        with self._lock:
            if connector_id not in self._metrics:
                return

            metrics = self._metrics[connector_id]
            metrics.active_connections = max(0, metrics.active_connections - 1)
            metrics.last_activity = datetime.now()

            if error_message:
                metrics.failed_connections += 1

            # Record event
            self._record_event(
                connector_id=connector_id,
                event_type="disconnect",
                error_message=error_message,
                metadata={**(metadata or {}), "connection_id": connection_id}
            )

    def record_request_start(
        self,
        connector_id: str,
        request_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record the start of a request."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            self._request_start_times[connector_id][request_id] = datetime.now()

            # Record event
            self._record_event(
                connector_id=connector_id,
                event_type="request",
                metadata={**(metadata or {}), "request_id": request_id}
            )

    def record_request_complete(
        self,
        connector_id: str,
        request_id: str,
        success: bool = True,
        bytes_sent: int = 0,
        bytes_received: int = 0,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record the completion of a request."""
        with self._lock:
            if connector_id not in self._metrics:
                return

            metrics = self._metrics[connector_id]
            metrics.total_requests += 1
            metrics.bytes_sent += bytes_sent
            metrics.bytes_received += bytes_received
            metrics.last_activity = datetime.now()

            if success:
                metrics.successful_requests += 1
            else:
                metrics.failed_requests += 1

            # Calculate duration if we have start time
            duration_ms = None
            start_time = self._request_start_times[connector_id].pop(request_id, None)
            if start_time:
                duration_ms = (datetime.now() - start_time).total_seconds() * 1000

            # Record event
            self._record_event(
                connector_id=connector_id,
                event_type="response",
                duration_ms=duration_ms,
                bytes_transferred=bytes_sent + bytes_received,
                error_message=error_message,
                metadata={
                    **(metadata or {}),
                    "request_id": request_id,
                    "success": success,
                    "bytes_sent": bytes_sent,
                    "bytes_received": bytes_received
                }
            )

    def update_connection_pool_stats(
        self,
        connector_id: str,
        pool_size: int,
        active_connections: int,
        idle_connections: int,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Update connection pool statistics."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            metrics = self._metrics[connector_id]
            metrics.connection_pool_size = pool_size
            metrics.connection_pool_active = active_connections
            metrics.connection_pool_idle = idle_connections
            metrics.last_activity = datetime.now()

            if metadata:
                metrics.metadata.update(metadata)

    def get_connector_metrics(self, connector_id: str) -> Optional[ConnectionData]:
        """Get current connection metrics for a connector."""
        with self._lock:
            if connector_id not in self._metrics:
                return None

            metrics = self._metrics[connector_id]

            # Update uptime
            start_time = self._connection_start_times.get(connector_id)
            if start_time:
                metrics.uptime = datetime.now() - start_time

            return metrics

    def get_all_metrics(self) -> Dict[str, ConnectionData]:
        """Get connection metrics for all connectors."""
        with self._lock:
            result = {}
            for connector_id, metrics in self._metrics.items():
                # Update uptime
                start_time = self._connection_start_times.get(connector_id)
                if start_time:
                    metrics.uptime = datetime.now() - start_time
                result[connector_id] = metrics

            return result

    def get_aggregate_metrics(self) -> Dict[str, Any]:
        """Get aggregated metrics across all connectors."""
        with self._lock:
            if not self._metrics:
                return {}

            total_active = sum(m.active_connections for m in self._metrics.values())
            total_connections = sum(m.total_connections for m in self._metrics.values())
            total_requests = sum(m.total_requests for m in self._metrics.values())
            total_successful = sum(m.successful_requests for m in self._metrics.values())
            total_failed = sum(m.failed_requests for m in self._metrics.values())
            total_bytes_sent = sum(m.bytes_sent for m in self._metrics.values())
            total_bytes_received = sum(m.bytes_received for m in self._metrics.values())

            return {
                "total_connectors": len(self._metrics),
                "total_active_connections": total_active,
                "total_connections": total_connections,
                "total_requests": total_requests,
                "total_successful_requests": total_successful,
                "total_failed_requests": total_failed,
                "overall_success_rate": total_successful / max(total_requests, 1),
                "overall_failure_rate": total_failed / max(total_requests, 1),
                "total_bytes_sent": total_bytes_sent,
                "total_bytes_received": total_bytes_received,
                "total_bandwidth": total_bytes_sent + total_bytes_received,
                "timestamp": datetime.now().isoformat()
            }

    def get_recent_events(
        self,
        connector_id: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent connection events."""
        with self._lock:
            events = list(self._events)

            # Filter by connector if specified
            if connector_id:
                events = [e for e in events if e.connector_id == connector_id]

            # Filter by event type if specified
            if event_type:
                events = [e for e in events if e.event_type == event_type]

            # Sort by timestamp (most recent first) and limit
            events.sort(key=lambda e: e.timestamp, reverse=True)
            events = events[:limit]

            return [
                {
                    "connector_id": event.connector_id,
                    "event_type": event.event_type,
                    "timestamp": event.timestamp.isoformat(),
                    "duration_ms": event.duration_ms,
                    "bytes_transferred": event.bytes_transferred,
                    "error_message": event.error_message,
                    "metadata": event.metadata
                }
                for event in events
            ]

    def get_hourly_statistics(self, connector_id: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get hourly connection statistics for a connector."""
        with self._lock:
            stats = []
            now = datetime.now()

            for i in range(hours):
                hour_start = now - timedelta(hours=i)
                hour_key = hour_start.strftime("%Y-%m-%d-%H")

                hour_stats = self._hourly_stats.get(connector_id, {}).get(hour_key, {
                    "hour": hour_start.isoformat(),
                    "connections": 0,
                    "requests": 0,
                    "successful_requests": 0,
                    "failed_requests": 0,
                    "bytes_sent": 0,
                    "bytes_received": 0
                })

                stats.append(hour_stats)

            return list(reversed(stats))  # Return oldest to newest

    def get_throughput_metrics(self, connector_id: str, window_minutes: int = 5) -> Dict[str, float]:
        """Get throughput metrics for a connector over a time window."""
        with self._lock:
            if connector_id not in self._metrics:
                return {}

            # Calculate metrics over the specified window
            window_start = datetime.now() - timedelta(minutes=window_minutes)

            # Filter events within the window
            recent_events = [
                event for event in self._events
                if (event.connector_id == connector_id and
                    event.timestamp >= window_start and
                    event.event_type == "response")
            ]

            if not recent_events:
                return {
                    "requests_per_minute": 0.0,
                    "bytes_per_second": 0.0,
                    "avg_request_size": 0.0,
                    "success_rate": 0.0
                }

            # Calculate throughput metrics
            total_requests = len(recent_events)
            successful_requests = sum(1 for e in recent_events if not e.error_message)
            total_bytes = sum(e.bytes_transferred or 0 for e in recent_events)

            requests_per_minute = total_requests / window_minutes
            bytes_per_second = total_bytes / (window_minutes * 60)
            avg_request_size = total_bytes / max(total_requests, 1)
            success_rate = successful_requests / max(total_requests, 1)

            return {
                "requests_per_minute": requests_per_minute,
                "bytes_per_second": bytes_per_second,
                "avg_request_size": avg_request_size,
                "success_rate": success_rate,
                "window_minutes": window_minutes,
                "total_requests": total_requests,
                "successful_requests": successful_requests
            }

    def _record_event(
        self,
        connector_id: str,
        event_type: str,
        duration_ms: Optional[float] = None,
        bytes_transferred: Optional[int] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a connection event."""
        event = ConnectionEvent(
            connector_id=connector_id,
            event_type=event_type,
            timestamp=datetime.now(),
            duration_ms=duration_ms,
            bytes_transferred=bytes_transferred,
            error_message=error_message,
            metadata=metadata or {}
        )

        self._events.append(event)

        # Update hourly statistics
        self._update_hourly_stats(event)

    def _update_hourly_stats(self, event: ConnectionEvent) -> None:
        """Update hourly statistics with the event."""
        hour_key = event.timestamp.strftime("%Y-%m-%d-%H")

        if event.connector_id not in self._hourly_stats:
            self._hourly_stats[event.connector_id] = {}

        if hour_key not in self._hourly_stats[event.connector_id]:
            self._hourly_stats[event.connector_id][hour_key] = {
                "hour": event.timestamp.replace(minute=0, second=0, microsecond=0).isoformat(),
                "connections": 0,
                "requests": 0,
                "successful_requests": 0,
                "failed_requests": 0,
                "bytes_sent": 0,
                "bytes_received": 0
            }

        hour_stats = self._hourly_stats[event.connector_id][hour_key]

        if event.event_type == "connect":
            hour_stats["connections"] += 1
        elif event.event_type == "response":
            hour_stats["requests"] += 1
            if event.error_message:
                hour_stats["failed_requests"] += 1
            else:
                hour_stats["successful_requests"] += 1

            # Update bytes if available
            if event.bytes_transferred:
                if event.metadata.get("bytes_sent"):
                    hour_stats["bytes_sent"] += event.metadata["bytes_sent"]
                if event.metadata.get("bytes_received"):
                    hour_stats["bytes_received"] += event.metadata["bytes_received"]

    def cleanup_old_data(self) -> None:
        """Clean up old metrics data beyond retention period."""
        with self._lock:
            cutoff_time = datetime.now() - self.retention_period

            # Clean up events
            while self._events and self._events[0].timestamp < cutoff_time:
                self._events.popleft()

            # Clean up hourly stats
            cutoff_hour = cutoff_time.strftime("%Y-%m-%d-%H")
            for connector_id in list(self._hourly_stats.keys()):
                hours_to_remove = []
                for hour_key in self._hourly_stats[connector_id]:
                    if hour_key < cutoff_hour:
                        hours_to_remove.append(hour_key)

                for hour_key in hours_to_remove:
                    del self._hourly_stats[connector_id][hour_key]

                # Remove connector entry if no hours remain
                if not self._hourly_stats[connector_id]:
                    del self._hourly_stats[connector_id]

    def reset_connector_metrics(self, connector_id: str) -> None:
        """Reset metrics for a specific connector."""
        with self._lock:
            if connector_id in self._metrics:
                # Keep metadata but reset counters
                metadata = self._metrics[connector_id].metadata
                self._metrics[connector_id] = ConnectionData(
                    connector_id=connector_id,
                    metadata=metadata
                )
                self._connection_start_times[connector_id] = datetime.now()

                # Clear request start times
                self._request_start_times[connector_id].clear()

                logger.info(f"Reset connection metrics for connector: {connector_id}")

    def export_metrics(self, connector_id: Optional[str] = None) -> Dict[str, Any]:
        """Export metrics data for analysis or storage."""
        with self._lock:
            if connector_id:
                if connector_id not in self._metrics:
                    return {}

                return {
                    "connector_metrics": self._metrics[connector_id].to_dict(),
                    "recent_events": self.get_recent_events(connector_id, limit=500),
                    "hourly_statistics": self.get_hourly_statistics(connector_id),
                    "throughput_metrics": self.get_throughput_metrics(connector_id),
                    "export_timestamp": datetime.now().isoformat()
                }
            else:
                return {
                    "all_connector_metrics": {
                        conn_id: metrics.to_dict()
                        for conn_id, metrics in self._metrics.items()
                    },
                    "aggregate_metrics": self.get_aggregate_metrics(),
                    "recent_events": self.get_recent_events(limit=1000),
                    "export_timestamp": datetime.now().isoformat()
                }