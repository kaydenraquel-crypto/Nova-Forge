"""
Connector Health Monitoring for Nova Forge

Provides comprehensive health monitoring for all agent connectors with
real-time status tracking, health metrics collection, and alerting.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Set, Any, Callable, Union
from collections import defaultdict, deque
import threading
import json

from .health_checks import HealthCheck, HealthCheckResult, HealthStatus
from .circuit_breaker import CircuitBreaker, CircuitBreakerConfig
from .metrics.connection_metrics import ConnectionMetrics
from .metrics.latency_metrics import LatencyMetrics
from .metrics.error_metrics import ErrorMetrics

logger = logging.getLogger(__name__)


class ConnectorType(Enum):
    """Types of agent connectors."""
    CLAUDE = "claude"
    CODEX = "codex"
    GEMINI = "gemini"
    CURSOR = "cursor"
    AIDER = "aider"
    CUSTOM = "custom"


class ConnectorHealthStatus(Enum):
    """Health status levels for connectors."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"
    MAINTENANCE = "maintenance"


@dataclass
class ConnectorHealthMetrics:
    """Health metrics for a connector."""
    connector_id: str
    connector_type: ConnectorType
    status: ConnectorHealthStatus = ConnectorHealthStatus.UNKNOWN
    last_check: Optional[datetime] = None
    uptime_percentage: float = 0.0
    error_rate: float = 0.0
    average_latency: float = 0.0
    success_rate: float = 0.0
    active_connections: int = 0
    total_requests: int = 0
    failed_requests: int = 0
    circuit_breaker_state: str = "closed"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HealthAlert:
    """Health alert for connector issues."""
    connector_id: str
    severity: str  # "critical", "warning", "info"
    message: str
    timestamp: datetime
    alert_type: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class ConnectorHealthMonitor:
    """
    Main health monitoring system for agent connectors.

    Features:
    - Real-time health monitoring
    - Circuit breaker integration
    - Health metrics collection
    - Alert generation
    - Self-healing capabilities
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.connectors: Dict[str, ConnectorHealthMetrics] = {}
        self.health_checks: Dict[str, List[HealthCheck]] = defaultdict(list)
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.alerts: deque = deque(maxlen=1000)

        # Metrics collectors
        self.connection_metrics = ConnectionMetrics()
        self.latency_metrics = LatencyMetrics()
        self.error_metrics = ErrorMetrics()

        # Monitoring configuration
        self.check_interval = self.config.get("check_interval", 30)  # seconds
        self.alert_threshold = self.config.get("alert_threshold", 5)  # failures
        self.recovery_threshold = self.config.get("recovery_threshold", 3)  # successes

        # Runtime state
        self._monitoring_active = False
        self._monitoring_task: Optional[asyncio.Task] = None
        self._lock = threading.RLock()

        # Alert handlers
        self._alert_handlers: List[Callable[[HealthAlert], None]] = []

        logger.info("Connector health monitor initialized")

    def register_connector(
        self,
        connector_id: str,
        connector_type: ConnectorType,
        health_checks: Optional[List[HealthCheck]] = None,
        circuit_breaker_config: Optional[CircuitBreakerConfig] = None
    ) -> None:
        """Register a connector for health monitoring."""
        with self._lock:
            # Create health metrics
            self.connectors[connector_id] = ConnectorHealthMetrics(
                connector_id=connector_id,
                connector_type=connector_type,
                status=ConnectorHealthStatus.UNKNOWN
            )

            # Register health checks
            if health_checks:
                self.health_checks[connector_id] = health_checks
            else:
                # Default health checks
                self.health_checks[connector_id] = self._create_default_health_checks(
                    connector_id, connector_type
                )

            # Create circuit breaker
            cb_config = circuit_breaker_config or CircuitBreakerConfig()
            self.circuit_breakers[connector_id] = CircuitBreaker(
                name=f"{connector_id}_circuit_breaker",
                config=cb_config
            )

            logger.info(f"Registered connector for health monitoring: {connector_id}")

    def unregister_connector(self, connector_id: str) -> None:
        """Unregister a connector from health monitoring."""
        with self._lock:
            self.connectors.pop(connector_id, None)
            self.health_checks.pop(connector_id, None)
            self.circuit_breakers.pop(connector_id, None)

            logger.info(f"Unregistered connector from health monitoring: {connector_id}")

    async def start_monitoring(self) -> None:
        """Start the health monitoring process."""
        if self._monitoring_active:
            logger.warning("Health monitoring is already active")
            return

        self._monitoring_active = True
        self._monitoring_task = asyncio.create_task(self._monitoring_loop())

        logger.info("Started connector health monitoring")

    async def stop_monitoring(self) -> None:
        """Stop the health monitoring process."""
        if not self._monitoring_active:
            return

        self._monitoring_active = False

        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass

        logger.info("Stopped connector health monitoring")

    async def check_connector_health(self, connector_id: str) -> ConnectorHealthMetrics:
        """Perform health check for a specific connector."""
        if connector_id not in self.connectors:
            raise ValueError(f"Connector not registered: {connector_id}")

        metrics = self.connectors[connector_id]
        health_checks = self.health_checks[connector_id]

        # Run all health checks
        results = []
        for health_check in health_checks:
            try:
                result = await health_check.execute()
                results.append(result)
            except Exception as e:
                logger.error(f"Health check failed for {connector_id}: {e}")
                results.append(HealthCheckResult(
                    check_name=health_check.name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"Health check error: {e}",
                    timestamp=datetime.now()
                ))

        # Determine overall health status
        overall_status = self._determine_health_status(results)

        # Update metrics
        metrics.status = overall_status
        metrics.last_check = datetime.now()

        # Update circuit breaker
        circuit_breaker = self.circuit_breakers[connector_id]
        if overall_status == ConnectorHealthStatus.HEALTHY:
            circuit_breaker.record_success()
        else:
            circuit_breaker.record_failure()

        metrics.circuit_breaker_state = circuit_breaker.state.value

        # Collect performance metrics
        await self._collect_performance_metrics(connector_id, metrics)

        # Check for alerts
        await self._check_alerts(connector_id, metrics, results)

        return metrics

    def get_connector_health(self, connector_id: str) -> Optional[ConnectorHealthMetrics]:
        """Get current health metrics for a connector."""
        return self.connectors.get(connector_id)

    def get_all_connector_health(self) -> Dict[str, ConnectorHealthMetrics]:
        """Get health metrics for all connectors."""
        return dict(self.connectors)

    def add_alert_handler(self, handler: Callable[[HealthAlert], None]) -> None:
        """Add an alert handler function."""
        self._alert_handlers.append(handler)

    def get_recent_alerts(self, limit: int = 50) -> List[HealthAlert]:
        """Get recent health alerts."""
        return list(self.alerts)[-limit:]

    async def trigger_self_healing(self, connector_id: str) -> bool:
        """Trigger self-healing for a connector."""
        if connector_id not in self.connectors:
            return False

        try:
            # Reset circuit breaker
            circuit_breaker = self.circuit_breakers[connector_id]
            circuit_breaker.reset()

            # Clear error metrics
            self.error_metrics.clear_connector_errors(connector_id)

            # Force health check
            await self.check_connector_health(connector_id)

            logger.info(f"Self-healing triggered for connector: {connector_id}")
            return True

        except Exception as e:
            logger.error(f"Self-healing failed for {connector_id}: {e}")
            return False

    def _create_default_health_checks(
        self,
        connector_id: str,
        connector_type: ConnectorType
    ) -> List[HealthCheck]:
        """Create default health checks for a connector type."""
        checks = []

        # Connection check
        checks.append(HealthCheck(
            name=f"{connector_id}_connection",
            description=f"Connection health for {connector_id}",
            check_function=lambda: self._check_connection(connector_id),
            timeout=5.0,
            critical=True
        ))

        # Response time check
        checks.append(HealthCheck(
            name=f"{connector_id}_response_time",
            description=f"Response time check for {connector_id}",
            check_function=lambda: self._check_response_time(connector_id),
            timeout=10.0,
            critical=False
        ))

        # Error rate check
        checks.append(HealthCheck(
            name=f"{connector_id}_error_rate",
            description=f"Error rate check for {connector_id}",
            check_function=lambda: self._check_error_rate(connector_id),
            timeout=5.0,
            critical=True
        ))

        return checks

    async def _monitoring_loop(self) -> None:
        """Main monitoring loop."""
        while self._monitoring_active:
            try:
                # Check health for all registered connectors
                tasks = []
                for connector_id in list(self.connectors.keys()):
                    task = asyncio.create_task(
                        self.check_connector_health(connector_id)
                    )
                    tasks.append(task)

                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)

                # Wait for next check interval
                await asyncio.sleep(self.check_interval)

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(5)  # Brief pause before retrying

    def _determine_health_status(
        self,
        results: List[HealthCheckResult]
    ) -> ConnectorHealthStatus:
        """Determine overall health status from check results."""
        if not results:
            return ConnectorHealthStatus.UNKNOWN

        critical_failures = sum(1 for r in results
                              if r.status == HealthStatus.UNHEALTHY and r.critical)
        failures = sum(1 for r in results if r.status == HealthStatus.UNHEALTHY)
        warnings = sum(1 for r in results if r.status == HealthStatus.DEGRADED)

        if critical_failures > 0:
            return ConnectorHealthStatus.UNHEALTHY
        elif failures > len(results) * 0.5:  # More than 50% failures
            return ConnectorHealthStatus.UNHEALTHY
        elif failures > 0 or warnings > 0:
            return ConnectorHealthStatus.DEGRADED
        else:
            return ConnectorHealthStatus.HEALTHY

    async def _collect_performance_metrics(
        self,
        connector_id: str,
        metrics: ConnectorHealthMetrics
    ) -> None:
        """Collect performance metrics for a connector."""
        # Get connection metrics
        conn_metrics = self.connection_metrics.get_connector_metrics(connector_id)
        if conn_metrics:
            metrics.active_connections = conn_metrics.active_connections
            metrics.total_requests = conn_metrics.total_requests

        # Get latency metrics
        latency_data = self.latency_metrics.get_connector_latency(connector_id)
        if latency_data:
            metrics.average_latency = latency_data.average_latency

        # Get error metrics
        error_data = self.error_metrics.get_connector_errors(connector_id)
        if error_data:
            metrics.failed_requests = error_data.total_errors
            if metrics.total_requests > 0:
                metrics.error_rate = metrics.failed_requests / metrics.total_requests
                metrics.success_rate = 1.0 - metrics.error_rate

    async def _check_alerts(
        self,
        connector_id: str,
        metrics: ConnectorHealthMetrics,
        results: List[HealthCheckResult]
    ) -> None:
        """Check for alert conditions and generate alerts."""
        # High error rate alert
        if metrics.error_rate > 0.1:  # 10% error rate threshold
            alert = HealthAlert(
                connector_id=connector_id,
                severity="critical" if metrics.error_rate > 0.5 else "warning",
                message=f"High error rate: {metrics.error_rate:.2%}",
                timestamp=datetime.now(),
                alert_type="error_rate"
            )
            await self._send_alert(alert)

        # High latency alert
        if metrics.average_latency > 5000:  # 5 second threshold
            alert = HealthAlert(
                connector_id=connector_id,
                severity="warning",
                message=f"High latency: {metrics.average_latency:.0f}ms",
                timestamp=datetime.now(),
                alert_type="high_latency"
            )
            await self._send_alert(alert)

        # Circuit breaker open alert
        if metrics.circuit_breaker_state == "open":
            alert = HealthAlert(
                connector_id=connector_id,
                severity="critical",
                message="Circuit breaker is open",
                timestamp=datetime.now(),
                alert_type="circuit_breaker"
            )
            await self._send_alert(alert)

        # Failed health checks
        for result in results:
            if result.status == HealthStatus.UNHEALTHY and result.critical:
                alert = HealthAlert(
                    connector_id=connector_id,
                    severity="critical",
                    message=f"Critical health check failed: {result.message}",
                    timestamp=datetime.now(),
                    alert_type="health_check",
                    metadata={"check_name": result.check_name}
                )
                await self._send_alert(alert)

    async def _send_alert(self, alert: HealthAlert) -> None:
        """Send an alert to all registered handlers."""
        self.alerts.append(alert)

        for handler in self._alert_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(alert)
                else:
                    handler(alert)
            except Exception as e:
                logger.error(f"Error in alert handler: {e}")

    async def _check_connection(self, connector_id: str) -> HealthCheckResult:
        """Check connection health for a connector."""
        # This would be implemented based on connector type
        # For now, simulate a connection check
        return HealthCheckResult(
            check_name="connection",
            status=HealthStatus.HEALTHY,
            message="Connection is active",
            timestamp=datetime.now(),
            critical=True
        )

    async def _check_response_time(self, connector_id: str) -> HealthCheckResult:
        """Check response time for a connector."""
        latency_data = self.latency_metrics.get_connector_latency(connector_id)

        if latency_data and latency_data.average_latency > 10000:  # 10 seconds
            return HealthCheckResult(
                check_name="response_time",
                status=HealthStatus.DEGRADED,
                message=f"High response time: {latency_data.average_latency:.0f}ms",
                timestamp=datetime.now(),
                critical=False
            )

        return HealthCheckResult(
            check_name="response_time",
            status=HealthStatus.HEALTHY,
            message="Response time is acceptable",
            timestamp=datetime.now(),
            critical=False
        )

    async def _check_error_rate(self, connector_id: str) -> HealthCheckResult:
        """Check error rate for a connector."""
        error_data = self.error_metrics.get_connector_errors(connector_id)

        if error_data and error_data.error_rate > 0.2:  # 20% error rate
            return HealthCheckResult(
                check_name="error_rate",
                status=HealthStatus.UNHEALTHY,
                message=f"High error rate: {error_data.error_rate:.2%}",
                timestamp=datetime.now(),
                critical=True
            )

        return HealthCheckResult(
            check_name="error_rate",
            status=HealthStatus.HEALTHY,
            message="Error rate is acceptable",
            timestamp=datetime.now(),
            critical=True
        )


# Global health monitor instance
_health_monitor: Optional[ConnectorHealthMonitor] = None


def get_health_monitor() -> ConnectorHealthMonitor:
    """Get the global health monitor instance."""
    global _health_monitor
    if _health_monitor is None:
        _health_monitor = ConnectorHealthMonitor()
    return _health_monitor