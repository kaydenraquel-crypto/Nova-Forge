"""
Agent monitoring system for Nova Forge load balancer.

Provides real-time monitoring of agent health, performance metrics,
and automatic failure detection with recovery strategies.
"""

from typing import Dict, List, Optional, Callable, Any, Set
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import logging
from datetime import datetime, timedelta
import aiohttp
import json
from collections import defaultdict, deque
import statistics
import threading

from .load_balancer import AgentLoadMetrics, AgentStatus

logger = logging.getLogger(__name__)


class AgentHealthStatus(Enum):
    """Detailed agent health status levels."""
    EXCELLENT = "excellent"        # > 0.9 health score
    GOOD = "good"                 # 0.7 - 0.9 health score
    FAIR = "fair"                 # 0.5 - 0.7 health score
    POOR = "poor"                 # 0.3 - 0.5 health score
    CRITICAL = "critical"         # < 0.3 health score
    UNREACHABLE = "unreachable"   # Cannot connect


class MonitoringMode(Enum):
    """Monitoring operation modes."""
    PASSIVE = "passive"    # Monitor only, no intervention
    ACTIVE = "active"      # Monitor and alert
    REACTIVE = "reactive"  # Monitor, alert, and attempt recovery


@dataclass
class MonitoringConfig:
    """Configuration for agent monitoring."""
    heartbeat_interval: float = 30.0  # Seconds between heartbeats
    health_check_interval: float = 60.0  # Seconds between health checks
    timeout_duration: float = 10.0  # Request timeout in seconds
    max_retries: int = 3  # Max retries for failed health checks
    failure_threshold: int = 3  # Failures before marking agent unhealthy
    recovery_threshold: int = 2  # Successes needed to mark agent healthy
    monitoring_mode: MonitoringMode = MonitoringMode.ACTIVE
    enable_detailed_metrics: bool = True
    enable_predictive_alerts: bool = True
    alert_cooldown: float = 300.0  # Seconds between duplicate alerts
    metrics_retention: int = 1000  # Number of metric snapshots to retain


@dataclass
class HealthCheckResult:
    """Result of an agent health check."""
    agent_id: str
    timestamp: datetime
    success: bool
    response_time: float  # milliseconds
    status_code: Optional[int] = None
    error_message: Optional[str] = None
    detailed_metrics: Optional[Dict[str, Any]] = None


@dataclass
class AgentAlert:
    """Alert for agent health issues."""
    agent_id: str
    alert_type: str
    severity: str  # INFO, WARNING, ERROR, CRITICAL
    message: str
    timestamp: datetime
    metrics_snapshot: Optional[AgentLoadMetrics] = None
    resolved: bool = False
    resolution_time: Optional[datetime] = None


class AgentMonitor:
    """
    Comprehensive agent monitoring system.

    Monitors agent health, performance, and availability with automatic
    alerting and recovery capabilities.
    """

    def __init__(self, config: Optional[MonitoringConfig] = None):
        self.config = config or MonitoringConfig()
        self.agents: Dict[str, str] = {}  # agent_id -> endpoint_url
        self.agent_metrics: Dict[str, AgentLoadMetrics] = {}
        self.health_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=self.config.metrics_retention)
        )
        self.failure_counts: Dict[str, int] = defaultdict(int)
        self.recovery_counts: Dict[str, int] = defaultdict(int)
        self.last_alerts: Dict[str, datetime] = {}
        self.active_alerts: Dict[str, List[AgentAlert]] = defaultdict(list)
        self.alert_callbacks: List[Callable[[AgentAlert], None]] = []
        self.monitoring_tasks: Dict[str, asyncio.Task] = {}
        self.session: Optional[aiohttp.ClientSession] = None
        self._running = False
        self._lock = threading.RLock()

    async def start_monitoring(self) -> None:
        """Start the monitoring system."""
        if self._running:
            return

        self._running = True
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.config.timeout_duration)
        )

        logger.info("Agent monitoring system started")

    async def stop_monitoring(self) -> None:
        """Stop the monitoring system."""
        if not self._running:
            return

        self._running = False

        # Cancel all monitoring tasks
        for task in self.monitoring_tasks.values():
            task.cancel()

        try:
            await asyncio.gather(*self.monitoring_tasks.values(), return_exceptions=True)
        except Exception as e:
            logger.warning(f"Error stopping monitoring tasks: {e}")

        if self.session:
            await self.session.close()

        self.monitoring_tasks.clear()
        logger.info("Agent monitoring system stopped")

    async def register_agent(self, agent_id: str, endpoint_url: str) -> None:
        """Register an agent for monitoring."""
        with self._lock:
            self.agents[agent_id] = endpoint_url

            if self._running and agent_id not in self.monitoring_tasks:
                # Start monitoring task for this agent
                task = asyncio.create_task(self._monitor_agent(agent_id))
                self.monitoring_tasks[agent_id] = task

        logger.info(f"Registered agent {agent_id} for monitoring")

    async def unregister_agent(self, agent_id: str) -> None:
        """Unregister an agent from monitoring."""
        with self._lock:
            self.agents.pop(agent_id, None)
            self.agent_metrics.pop(agent_id, None)
            self.health_history.pop(agent_id, None)
            self.failure_counts.pop(agent_id, 0)
            self.recovery_counts.pop(agent_id, 0)
            self.last_alerts.pop(agent_id, None)
            self.active_alerts.pop(agent_id, None)

            # Cancel monitoring task
            if agent_id in self.monitoring_tasks:
                self.monitoring_tasks[agent_id].cancel()
                del self.monitoring_tasks[agent_id]

        logger.info(f"Unregistered agent {agent_id} from monitoring")

    async def get_agent_health(self, agent_id: str) -> Optional[AgentHealthStatus]:
        """Get current health status for an agent."""
        with self._lock:
            if agent_id not in self.agent_metrics:
                return None

            health_score = self.agent_metrics[agent_id].health_score

            if health_score >= 0.9:
                return AgentHealthStatus.EXCELLENT
            elif health_score >= 0.7:
                return AgentHealthStatus.GOOD
            elif health_score >= 0.5:
                return AgentHealthStatus.FAIR
            elif health_score >= 0.3:
                return AgentHealthStatus.POOR
            else:
                return AgentHealthStatus.CRITICAL

    async def get_all_agent_health(self) -> Dict[str, AgentHealthStatus]:
        """Get health status for all monitored agents."""
        health_status = {}
        for agent_id in self.agents:
            status = await self.get_agent_health(agent_id)
            if status:
                health_status[agent_id] = status
        return health_status

    async def get_agent_metrics(self, agent_id: str) -> Optional[AgentLoadMetrics]:
        """Get current metrics for an agent."""
        with self._lock:
            return self.agent_metrics.get(agent_id)

    async def get_health_trends(self, agent_id: str, duration_hours: float = 24) -> Dict[str, Any]:
        """Get health trends for an agent over a time period."""
        with self._lock:
            if agent_id not in self.health_history:
                return {}

            history = self.health_history[agent_id]
            cutoff_time = datetime.now() - timedelta(hours=duration_hours)

            # Filter recent history
            recent_checks = [
                check for check in history
                if check.timestamp >= cutoff_time
            ]

            if not recent_checks:
                return {}

            # Calculate trends
            response_times = [check.response_time for check in recent_checks if check.success]
            success_rate = sum(1 for check in recent_checks if check.success) / len(recent_checks)

            return {
                'total_checks': len(recent_checks),
                'success_rate': success_rate,
                'failure_rate': 1.0 - success_rate,
                'average_response_time': statistics.mean(response_times) if response_times else 0,
                'median_response_time': statistics.median(response_times) if response_times else 0,
                'max_response_time': max(response_times) if response_times else 0,
                'min_response_time': min(response_times) if response_times else 0,
                'response_time_trend': await self._calculate_trend(response_times),
                'recent_failures': len(recent_checks) - len([c for c in recent_checks if c.success])
            }

    async def add_alert_callback(self, callback: Callable[[AgentAlert], None]) -> None:
        """Add a callback for agent alerts."""
        self.alert_callbacks.append(callback)

    async def get_active_alerts(self, agent_id: Optional[str] = None) -> List[AgentAlert]:
        """Get active alerts for an agent or all agents."""
        with self._lock:
            if agent_id:
                return [alert for alert in self.active_alerts.get(agent_id, []) if not alert.resolved]
            else:
                all_alerts = []
                for alerts in self.active_alerts.values():
                    all_alerts.extend([alert for alert in alerts if not alert.resolved])
                return all_alerts

    async def resolve_alert(self, agent_id: str, alert_type: str) -> bool:
        """Mark an alert as resolved."""
        with self._lock:
            if agent_id in self.active_alerts:
                for alert in self.active_alerts[agent_id]:
                    if alert.alert_type == alert_type and not alert.resolved:
                        alert.resolved = True
                        alert.resolution_time = datetime.now()
                        logger.info(f"Resolved alert {alert_type} for agent {agent_id}")
                        return True
        return False

    async def _monitor_agent(self, agent_id: str) -> None:
        """Main monitoring loop for a single agent."""
        logger.info(f"Started monitoring agent {agent_id}")

        while self._running and agent_id in self.agents:
            try:
                # Perform health check
                health_result = await self._perform_health_check(agent_id)

                # Update metrics and history
                await self._update_agent_health(agent_id, health_result)

                # Check for alerts
                await self._check_alerts(agent_id, health_result)

                # Wait before next check
                await asyncio.sleep(self.config.health_check_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error monitoring agent {agent_id}: {e}")
                await asyncio.sleep(self.config.health_check_interval)

        logger.info(f"Stopped monitoring agent {agent_id}")

    async def _perform_health_check(self, agent_id: str) -> HealthCheckResult:
        """Perform a health check on an agent."""
        endpoint_url = self.agents[agent_id]
        start_time = time.time()

        try:
            # Perform health check request
            health_url = f"{endpoint_url.rstrip('/')}/health"

            async with self.session.get(health_url) as response:
                response_time = (time.time() - start_time) * 1000  # Convert to milliseconds

                if response.status == 200:
                    # Try to get detailed metrics
                    try:
                        metrics_data = await response.json()
                        detailed_metrics = metrics_data if isinstance(metrics_data, dict) else None
                    except:
                        detailed_metrics = None

                    return HealthCheckResult(
                        agent_id=agent_id,
                        timestamp=datetime.now(),
                        success=True,
                        response_time=response_time,
                        status_code=response.status,
                        detailed_metrics=detailed_metrics
                    )
                else:
                    return HealthCheckResult(
                        agent_id=agent_id,
                        timestamp=datetime.now(),
                        success=False,
                        response_time=response_time,
                        status_code=response.status,
                        error_message=f"HTTP {response.status}"
                    )

        except asyncio.TimeoutError:
            return HealthCheckResult(
                agent_id=agent_id,
                timestamp=datetime.now(),
                success=False,
                response_time=(time.time() - start_time) * 1000,
                error_message="Request timeout"
            )
        except Exception as e:
            return HealthCheckResult(
                agent_id=agent_id,
                timestamp=datetime.now(),
                success=False,
                response_time=(time.time() - start_time) * 1000,
                error_message=str(e)
            )

    async def _update_agent_health(self, agent_id: str, health_result: HealthCheckResult) -> None:
        """Update agent health metrics based on health check result."""
        with self._lock:
            # Add to history
            self.health_history[agent_id].append(health_result)

            # Update failure/recovery counts
            if health_result.success:
                self.recovery_counts[agent_id] += 1
                self.failure_counts[agent_id] = max(0, self.failure_counts[agent_id] - 1)
            else:
                self.failure_counts[agent_id] += 1
                self.recovery_counts[agent_id] = 0

            # Update or create agent metrics
            if agent_id not in self.agent_metrics:
                # Create initial metrics
                self.agent_metrics[agent_id] = AgentLoadMetrics(
                    agent_id=agent_id,
                    current_load=0.0,
                    active_connections=0,
                    total_requests=0,
                    successful_requests=0,
                    failed_requests=0,
                    average_response_time=health_result.response_time,
                    cpu_usage=0.0,
                    memory_usage=0.0,
                    queue_depth=0,
                    capabilities=[],
                    last_heartbeat=health_result.timestamp,
                    status=AgentStatus.HEALTHY if health_result.success else AgentStatus.UNAVAILABLE
                )
            else:
                # Update existing metrics
                metrics = self.agent_metrics[agent_id]
                metrics.last_heartbeat = health_result.timestamp
                metrics.average_response_time = (
                    metrics.average_response_time * 0.8 + health_result.response_time * 0.2
                )

                # Update detailed metrics if available
                if health_result.detailed_metrics:
                    self._update_detailed_metrics(metrics, health_result.detailed_metrics)

                # Update status based on failure count
                if self.failure_counts[agent_id] >= self.config.failure_threshold:
                    metrics.status = AgentStatus.UNAVAILABLE
                elif self.failure_counts[agent_id] > 1:
                    metrics.status = AgentStatus.DEGRADED
                else:
                    metrics.status = AgentStatus.HEALTHY

    def _update_detailed_metrics(self, metrics: AgentLoadMetrics, detailed_data: Dict[str, Any]) -> None:
        """Update detailed metrics from health check response."""
        # Update metrics from detailed response
        if 'load' in detailed_data:
            metrics.current_load = float(detailed_data['load'])

        if 'connections' in detailed_data:
            metrics.active_connections = int(detailed_data['connections'])

        if 'cpu_usage' in detailed_data:
            metrics.cpu_usage = float(detailed_data['cpu_usage'])

        if 'memory_usage' in detailed_data:
            metrics.memory_usage = float(detailed_data['memory_usage'])

        if 'queue_depth' in detailed_data:
            metrics.queue_depth = int(detailed_data['queue_depth'])

        if 'capabilities' in detailed_data:
            metrics.capabilities = detailed_data['capabilities']

        if 'requests' in detailed_data:
            req_data = detailed_data['requests']
            metrics.total_requests = req_data.get('total', 0)
            metrics.successful_requests = req_data.get('successful', 0)
            metrics.failed_requests = req_data.get('failed', 0)

    async def _check_alerts(self, agent_id: str, health_result: HealthCheckResult) -> None:
        """Check for alert conditions and generate alerts."""
        current_time = datetime.now()

        # Check cooldown period
        last_alert_time = self.last_alerts.get(agent_id)
        if last_alert_time and (current_time - last_alert_time).total_seconds() < self.config.alert_cooldown:
            return

        alerts_to_generate = []

        # Check for failure threshold
        if self.failure_counts[agent_id] >= self.config.failure_threshold:
            alerts_to_generate.append(AgentAlert(
                agent_id=agent_id,
                alert_type="agent_unreachable",
                severity="CRITICAL",
                message=f"Agent {agent_id} has failed {self.failure_counts[agent_id]} consecutive health checks",
                timestamp=current_time,
                metrics_snapshot=self.agent_metrics.get(agent_id)
            ))

        # Check for high response time
        if health_result.success and health_result.response_time > 5000:  # 5 seconds
            alerts_to_generate.append(AgentAlert(
                agent_id=agent_id,
                alert_type="high_response_time",
                severity="WARNING",
                message=f"Agent {agent_id} response time is {health_result.response_time:.0f}ms",
                timestamp=current_time,
                metrics_snapshot=self.agent_metrics.get(agent_id)
            ))

        # Check for low health score
        if agent_id in self.agent_metrics:
            health_score = self.agent_metrics[agent_id].health_score
            if health_score < 0.3:
                alerts_to_generate.append(AgentAlert(
                    agent_id=agent_id,
                    alert_type="low_health_score",
                    severity="ERROR",
                    message=f"Agent {agent_id} health score is critically low: {health_score:.2f}",
                    timestamp=current_time,
                    metrics_snapshot=self.agent_metrics.get(agent_id)
                ))

        # Generate alerts
        for alert in alerts_to_generate:
            await self._generate_alert(alert)

    async def _generate_alert(self, alert: AgentAlert) -> None:
        """Generate and dispatch an alert."""
        with self._lock:
            self.active_alerts[alert.agent_id].append(alert)
            self.last_alerts[alert.agent_id] = alert.timestamp

        logger.warning(f"Generated {alert.severity} alert for {alert.agent_id}: {alert.message}")

        # Call alert callbacks
        for callback in self.alert_callbacks:
            try:
                callback(alert)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    async def _calculate_trend(self, values: List[float]) -> str:
        """Calculate trend direction for a series of values."""
        if len(values) < 3:
            return "insufficient_data"

        # Simple linear trend calculation
        recent_avg = statistics.mean(values[-5:]) if len(values) >= 5 else statistics.mean(values)
        older_avg = statistics.mean(values[:-5]) if len(values) >= 10 else statistics.mean(values[:-2])

        if recent_avg > older_avg * 1.1:
            return "increasing"
        elif recent_avg < older_avg * 0.9:
            return "decreasing"
        else:
            return "stable"

    def get_monitoring_stats(self) -> Dict[str, Any]:
        """Get comprehensive monitoring statistics."""
        with self._lock:
            total_agents = len(self.agents)
            healthy_agents = sum(
                1 for metrics in self.agent_metrics.values()
                if metrics.status == AgentStatus.HEALTHY
            )

            active_alerts = sum(
                len([alert for alert in alerts if not alert.resolved])
                for alerts in self.active_alerts.values()
            )

            return {
                'total_agents': total_agents,
                'healthy_agents': healthy_agents,
                'degraded_agents': total_agents - healthy_agents,
                'active_alerts': active_alerts,
                'total_health_checks': sum(len(history) for history in self.health_history.values()),
                'monitoring_config': {
                    'heartbeat_interval': self.config.heartbeat_interval,
                    'health_check_interval': self.config.health_check_interval,
                    'monitoring_mode': self.config.monitoring_mode.value,
                    'failure_threshold': self.config.failure_threshold
                },
                'system_status': 'healthy' if healthy_agents == total_agents else 'degraded'
            }