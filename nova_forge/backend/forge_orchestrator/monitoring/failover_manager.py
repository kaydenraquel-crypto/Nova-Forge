"""
Failover Management for Nova Forge

Provides intelligent failover capabilities for agent connectors with
automatic detection, graceful degradation, and recovery orchestration.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Union
import threading
from collections import defaultdict, deque
import json

from .health_checks import HealthCheck, HealthCheckResult, HealthStatus
from .circuit_breaker import CircuitBreaker, CircuitBreakerConfig, CircuitBreakerState

logger = logging.getLogger(__name__)


class FailoverStrategy(Enum):
    """Failover strategies for connectors."""
    ACTIVE_PASSIVE = "active_passive"  # One active, others standby
    ROUND_ROBIN = "round_robin"        # Rotate through available
    LOAD_BALANCED = "load_balanced"    # Distribute load across available
    PRIORITY_BASED = "priority_based"  # Use highest priority available
    CAPABILITY_BASED = "capability_based"  # Route based on capabilities


class ConnectorStatus(Enum):
    """Status of connectors in failover group."""
    ACTIVE = "active"
    STANDBY = "standby"
    FAILED = "failed"
    RECOVERING = "recovering"
    MAINTENANCE = "maintenance"


@dataclass
class ConnectorInfo:
    """Information about a connector in failover management."""
    connector_id: str
    connector_type: str
    endpoint: str
    priority: int = 1  # Higher number = higher priority
    capabilities: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Runtime state
    status: ConnectorStatus = ConnectorStatus.STANDBY
    last_used: Optional[datetime] = None
    failure_count: int = 0
    last_failure: Optional[datetime] = None
    recovery_attempts: int = 0
    last_health_check: Optional[datetime] = None
    current_load: float = 0.0  # 0.0 to 1.0


@dataclass
class FailoverGroupConfig:
    """Configuration for a failover group."""
    group_name: str
    strategy: FailoverStrategy = FailoverStrategy.PRIORITY_BASED

    # Health checking
    health_check_interval: float = 30.0  # seconds
    health_timeout: float = 10.0

    # Failover behavior
    max_failures: int = 3
    failure_window: float = 300.0  # 5 minutes
    recovery_delay: float = 60.0  # seconds
    recovery_timeout: float = 120.0

    # Load balancing (for load_balanced strategy)
    load_balance_method: str = "weighted_round_robin"  # "weighted_round_robin", "least_connections", "response_time"

    # Circuit breaker integration
    circuit_breaker_config: Optional[CircuitBreakerConfig] = None


@dataclass
class FailoverEvent:
    """Event representing a failover action."""
    group_name: str
    event_type: str  # "failover", "recovery", "status_change"
    from_connector: Optional[str]
    to_connector: Optional[str]
    reason: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


class FailoverGroup:
    """
    Manages failover for a group of connectors with the same capabilities.
    """

    def __init__(self, config: FailoverGroupConfig):
        self.config = config
        self.connectors: Dict[str, ConnectorInfo] = {}
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}

        # State tracking
        self.active_connector: Optional[str] = None
        self.last_failover: Optional[datetime] = None
        self.failover_count = 0

        # Load balancing state
        self._round_robin_index = 0
        self._load_tracking: Dict[str, float] = defaultdict(float)

        # Event tracking
        self.events: deque = deque(maxlen=1000)

        # Health monitoring
        self._health_check_task: Optional[asyncio.Task] = None
        self._monitoring_active = False

        # Lock for thread safety
        self._lock = threading.RLock()

        logger.info(f"Failover group '{config.group_name}' initialized with strategy: {config.strategy.value}")

    def add_connector(
        self,
        connector_info: ConnectorInfo,
        health_checks: Optional[List[HealthCheck]] = None
    ) -> None:
        """Add a connector to the failover group."""
        with self._lock:
            self.connectors[connector_info.connector_id] = connector_info

            # Create circuit breaker
            cb_config = self.config.circuit_breaker_config or CircuitBreakerConfig()
            self.circuit_breakers[connector_info.connector_id] = CircuitBreaker(
                name=f"{self.config.group_name}_{connector_info.connector_id}",
                config=cb_config
            )

            # Set as active if it's the first connector or has highest priority
            if self.active_connector is None or self._should_promote_connector(connector_info.connector_id):
                self._set_active_connector(connector_info.connector_id)

            self._record_event(
                "connector_added",
                to_connector=connector_info.connector_id,
                reason=f"Added connector with priority {connector_info.priority}"
            )

            logger.info(f"Added connector '{connector_info.connector_id}' to failover group '{self.config.group_name}'")

    def remove_connector(self, connector_id: str) -> None:
        """Remove a connector from the failover group."""
        with self._lock:
            if connector_id not in self.connectors:
                return

            # If removing active connector, failover to another
            if self.active_connector == connector_id:
                self._failover_from_connector(connector_id, "connector_removed")

            del self.connectors[connector_id]
            del self.circuit_breakers[connector_id]

            self._record_event(
                "connector_removed",
                from_connector=connector_id,
                reason="Connector manually removed"
            )

            logger.info(f"Removed connector '{connector_id}' from failover group '{self.config.group_name}'")

    async def get_active_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Get the active connector for handling requests."""
        with self._lock:
            if self.config.strategy == FailoverStrategy.ACTIVE_PASSIVE:
                return self._get_active_passive_connector(capabilities)
            elif self.config.strategy == FailoverStrategy.ROUND_ROBIN:
                return self._get_round_robin_connector(capabilities)
            elif self.config.strategy == FailoverStrategy.LOAD_BALANCED:
                return self._get_load_balanced_connector(capabilities)
            elif self.config.strategy == FailoverStrategy.PRIORITY_BASED:
                return self._get_priority_based_connector(capabilities)
            elif self.config.strategy == FailoverStrategy.CAPABILITY_BASED:
                return self._get_capability_based_connector(capabilities)

            return self.active_connector

    def _get_active_passive_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Get connector using active-passive strategy."""
        if self.active_connector and self._is_connector_available(self.active_connector, capabilities):
            return self.active_connector

        # Find best standby connector
        return self._find_best_standby_connector(capabilities)

    def _get_round_robin_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Get connector using round-robin strategy."""
        available_connectors = [
            conn_id for conn_id in self.connectors.keys()
            if self._is_connector_available(conn_id, capabilities)
        ]

        if not available_connectors:
            return None

        # Sort for consistent ordering
        available_connectors.sort()

        # Update round robin index
        self._round_robin_index = (self._round_robin_index + 1) % len(available_connectors)
        return available_connectors[self._round_robin_index]

    def _get_load_balanced_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Get connector using load balancing strategy."""
        available_connectors = [
            conn_id for conn_id in self.connectors.keys()
            if self._is_connector_available(conn_id, capabilities)
        ]

        if not available_connectors:
            return None

        if self.config.load_balance_method == "weighted_round_robin":
            return self._weighted_round_robin_selection(available_connectors)
        elif self.config.load_balance_method == "least_connections":
            return self._least_connections_selection(available_connectors)
        elif self.config.load_balance_method == "response_time":
            return self._response_time_selection(available_connectors)

        # Default to simple round robin
        return self._get_round_robin_connector(capabilities)

    def _get_priority_based_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Get connector using priority-based strategy."""
        available_connectors = [
            (conn_id, self.connectors[conn_id].priority)
            for conn_id in self.connectors.keys()
            if self._is_connector_available(conn_id, capabilities)
        ]

        if not available_connectors:
            return None

        # Sort by priority (highest first)
        available_connectors.sort(key=lambda x: x[1], reverse=True)
        return available_connectors[0][0]

    def _get_capability_based_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Get connector using capability-based strategy."""
        if not capabilities:
            return self._get_priority_based_connector()

        # Find connectors that have all required capabilities
        matching_connectors = []
        for conn_id, connector in self.connectors.items():
            if (self._is_connector_available(conn_id) and
                capabilities.issubset(connector.capabilities)):
                matching_connectors.append((conn_id, connector.priority))

        if not matching_connectors:
            # Fallback to any available connector
            return self._get_priority_based_connector()

        # Sort by priority and return highest
        matching_connectors.sort(key=lambda x: x[1], reverse=True)
        return matching_connectors[0][0]

    def _is_connector_available(self, connector_id: str, capabilities: Optional[Set[str]] = None) -> bool:
        """Check if a connector is available for use."""
        if connector_id not in self.connectors:
            return False

        connector = self.connectors[connector_id]

        # Check status
        if connector.status in [ConnectorStatus.FAILED, ConnectorStatus.MAINTENANCE]:
            return False

        # Check circuit breaker
        circuit_breaker = self.circuit_breakers.get(connector_id)
        if circuit_breaker and circuit_breaker.is_open:
            return False

        # Check capabilities if specified
        if capabilities and not capabilities.issubset(connector.capabilities):
            return False

        return True

    def _find_best_standby_connector(self, capabilities: Optional[Set[str]] = None) -> Optional[str]:
        """Find the best standby connector to promote."""
        standby_connectors = [
            (conn_id, conn.priority)
            for conn_id, conn in self.connectors.items()
            if (conn.status == ConnectorStatus.STANDBY and
                self._is_connector_available(conn_id, capabilities))
        ]

        if not standby_connectors:
            return None

        # Sort by priority (highest first)
        standby_connectors.sort(key=lambda x: x[1], reverse=True)
        return standby_connectors[0][0]

    def _weighted_round_robin_selection(self, available_connectors: List[str]) -> str:
        """Select connector using weighted round robin based on priority."""
        # Create weighted list based on priority
        weighted_list = []
        for conn_id in available_connectors:
            priority = self.connectors[conn_id].priority
            weighted_list.extend([conn_id] * priority)

        if not weighted_list:
            return available_connectors[0]

        self._round_robin_index = (self._round_robin_index + 1) % len(weighted_list)
        return weighted_list[self._round_robin_index]

    def _least_connections_selection(self, available_connectors: List[str]) -> str:
        """Select connector with least current load."""
        min_load = float('inf')
        best_connector = available_connectors[0]

        for conn_id in available_connectors:
            load = self.connectors[conn_id].current_load
            if load < min_load:
                min_load = load
                best_connector = conn_id

        return best_connector

    def _response_time_selection(self, available_connectors: List[str]) -> str:
        """Select connector with best response time."""
        # For now, use priority as proxy for response time
        # In practice, this would use actual response time metrics
        return self._get_priority_based_connector()

    async def record_success(self, connector_id: str) -> None:
        """Record successful operation for a connector."""
        with self._lock:
            if connector_id in self.connectors:
                connector = self.connectors[connector_id]
                connector.last_used = datetime.now()

                # Reset failure count on success
                if connector.failure_count > 0:
                    connector.failure_count = 0
                    connector.last_failure = None

                # Update circuit breaker
                circuit_breaker = self.circuit_breakers.get(connector_id)
                if circuit_breaker:
                    circuit_breaker.record_success()

    async def record_failure(self, connector_id: str, error: Optional[Exception] = None) -> None:
        """Record failed operation for a connector."""
        with self._lock:
            if connector_id not in self.connectors:
                return

            connector = self.connectors[connector_id]
            connector.failure_count += 1
            connector.last_failure = datetime.now()

            # Update circuit breaker
            circuit_breaker = self.circuit_breakers.get(connector_id)
            if circuit_breaker:
                circuit_breaker.record_failure(error)

            # Check if we should fail over
            if self._should_failover_connector(connector_id):
                await self._failover_from_connector(connector_id, f"Too many failures: {connector.failure_count}")

    def _should_failover_connector(self, connector_id: str) -> bool:
        """Check if a connector should be failed over."""
        connector = self.connectors[connector_id]

        # Check failure count threshold
        if connector.failure_count >= self.config.max_failures:
            return True

        # Check failure rate within time window
        if connector.last_failure:
            window_start = datetime.now() - timedelta(seconds=self.config.failure_window)
            if connector.last_failure >= window_start:
                # Check if failure rate is too high within window
                # This is a simplified check - in practice, you'd track all failures
                return connector.failure_count >= self.config.max_failures

        return False

    async def _failover_from_connector(self, failed_connector_id: str, reason: str) -> None:
        """Perform failover from a failed connector."""
        with self._lock:
            if failed_connector_id in self.connectors:
                # Mark connector as failed
                self.connectors[failed_connector_id].status = ConnectorStatus.FAILED

            # Find replacement if this was the active connector
            if self.active_connector == failed_connector_id:
                replacement = self._find_best_standby_connector()
                if replacement:
                    self._set_active_connector(replacement)

                    self._record_event(
                        "failover",
                        from_connector=failed_connector_id,
                        to_connector=replacement,
                        reason=reason
                    )

                    logger.warning(f"Failover in group '{self.config.group_name}': {failed_connector_id} -> {replacement}")
                else:
                    self.active_connector = None
                    self._record_event(
                        "no_failover_target",
                        from_connector=failed_connector_id,
                        reason="No available connectors for failover"
                    )

                    logger.error(f"No failover target available in group '{self.config.group_name}'")

    def _set_active_connector(self, connector_id: str) -> None:
        """Set a connector as active."""
        if connector_id in self.connectors:
            # Deactivate current active connector
            if self.active_connector and self.active_connector in self.connectors:
                self.connectors[self.active_connector].status = ConnectorStatus.STANDBY

            # Activate new connector
            self.active_connector = connector_id
            self.connectors[connector_id].status = ConnectorStatus.ACTIVE

            logger.info(f"Set active connector in group '{self.config.group_name}': {connector_id}")

    def _should_promote_connector(self, connector_id: str) -> bool:
        """Check if a connector should be promoted to active."""
        if not self.active_connector:
            return True

        current_active = self.connectors.get(self.active_connector)
        new_connector = self.connectors.get(connector_id)

        if not current_active or not new_connector:
            return False

        # Promote if new connector has higher priority
        return new_connector.priority > current_active.priority

    def _record_event(self, event_type: str, from_connector: str = None, to_connector: str = None, reason: str = "") -> None:
        """Record a failover event."""
        event = FailoverEvent(
            group_name=self.config.group_name,
            event_type=event_type,
            from_connector=from_connector,
            to_connector=to_connector,
            reason=reason,
            timestamp=datetime.now()
        )

        self.events.append(event)

    async def start_health_monitoring(self) -> None:
        """Start health monitoring for all connectors."""
        if self._monitoring_active:
            return

        self._monitoring_active = True
        self._health_check_task = asyncio.create_task(self._health_monitoring_loop())

        logger.info(f"Started health monitoring for failover group '{self.config.group_name}'")

    async def stop_health_monitoring(self) -> None:
        """Stop health monitoring."""
        self._monitoring_active = False

        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass

        logger.info(f"Stopped health monitoring for failover group '{self.config.group_name}'")

    async def _health_monitoring_loop(self) -> None:
        """Health monitoring loop."""
        while self._monitoring_active:
            try:
                await self._perform_health_checks()
                await asyncio.sleep(self.config.health_check_interval)
            except Exception as e:
                logger.error(f"Error in health monitoring loop for group '{self.config.group_name}': {e}")
                await asyncio.sleep(5)

    async def _perform_health_checks(self) -> None:
        """Perform health checks on all connectors."""
        tasks = []
        for connector_id in self.connectors.keys():
            task = asyncio.create_task(self._check_connector_health(connector_id))
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _check_connector_health(self, connector_id: str) -> None:
        """Check health of a specific connector."""
        try:
            connector = self.connectors[connector_id]
            connector.last_health_check = datetime.now()

            # Simple health check - in practice, this would be more sophisticated
            # For now, just check if connector is reachable
            if connector.status == ConnectorStatus.FAILED:
                # Attempt recovery if enough time has passed
                if self._should_attempt_recovery(connector_id):
                    await self._attempt_connector_recovery(connector_id)

        except Exception as e:
            logger.error(f"Health check failed for connector '{connector_id}': {e}")

    def _should_attempt_recovery(self, connector_id: str) -> bool:
        """Check if we should attempt recovery for a failed connector."""
        connector = self.connectors[connector_id]

        if connector.status != ConnectorStatus.FAILED:
            return False

        if not connector.last_failure:
            return True

        # Check if enough time has passed since last failure
        recovery_time = connector.last_failure + timedelta(seconds=self.config.recovery_delay)
        return datetime.now() >= recovery_time

    async def _attempt_connector_recovery(self, connector_id: str) -> None:
        """Attempt to recover a failed connector."""
        connector = self.connectors[connector_id]
        connector.recovery_attempts += 1
        connector.status = ConnectorStatus.RECOVERING

        try:
            # Reset circuit breaker
            circuit_breaker = self.circuit_breakers.get(connector_id)
            if circuit_breaker:
                circuit_breaker.reset()

            # Perform recovery check (simplified)
            # In practice, this would involve actual connectivity tests
            await asyncio.sleep(1)  # Simulate recovery check

            # Mark as recovered
            connector.status = ConnectorStatus.STANDBY
            connector.failure_count = 0
            connector.last_failure = None

            self._record_event(
                "recovery",
                to_connector=connector_id,
                reason=f"Connector recovered after {connector.recovery_attempts} attempts"
            )

            logger.info(f"Connector '{connector_id}' recovered in group '{self.config.group_name}'")

        except Exception as e:
            connector.status = ConnectorStatus.FAILED
            logger.error(f"Recovery failed for connector '{connector_id}': {e}")

    def get_group_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the failover group."""
        with self._lock:
            status_counts = defaultdict(int)
            for connector in self.connectors.values():
                status_counts[connector.status.value] += 1

            return {
                "group_name": self.config.group_name,
                "strategy": self.config.strategy.value,
                "active_connector": self.active_connector,
                "total_connectors": len(self.connectors),
                "status_counts": dict(status_counts),
                "last_failover": self.last_failover.isoformat() if self.last_failover else None,
                "failover_count": self.failover_count,
                "monitoring_active": self._monitoring_active
            }

    def get_connector_details(self) -> List[Dict[str, Any]]:
        """Get detailed information about all connectors."""
        with self._lock:
            details = []
            for connector in self.connectors.values():
                circuit_breaker = self.circuit_breakers.get(connector.connector_id)
                details.append({
                    "connector_id": connector.connector_id,
                    "connector_type": connector.connector_type,
                    "endpoint": connector.endpoint,
                    "priority": connector.priority,
                    "capabilities": list(connector.capabilities),
                    "status": connector.status.value,
                    "last_used": connector.last_used.isoformat() if connector.last_used else None,
                    "failure_count": connector.failure_count,
                    "last_failure": connector.last_failure.isoformat() if connector.last_failure else None,
                    "recovery_attempts": connector.recovery_attempts,
                    "last_health_check": connector.last_health_check.isoformat() if connector.last_health_check else None,
                    "current_load": connector.current_load,
                    "circuit_breaker_state": circuit_breaker.state.value if circuit_breaker else "unknown",
                    "metadata": connector.metadata
                })
            return details

    def get_recent_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent failover events."""
        recent_events = list(self.events)[-limit:]
        return [
            {
                "group_name": event.group_name,
                "event_type": event.event_type,
                "from_connector": event.from_connector,
                "to_connector": event.to_connector,
                "reason": event.reason,
                "timestamp": event.timestamp.isoformat(),
                "metadata": event.metadata
            }
            for event in recent_events
        ]


class FailoverManager:
    """
    Central manager for all failover groups and connector routing.
    """

    def __init__(self):
        self.groups: Dict[str, FailoverGroup] = {}
        self._lock = threading.RLock()

        logger.info("Failover manager initialized")

    def create_group(self, config: FailoverGroupConfig) -> FailoverGroup:
        """Create a new failover group."""
        with self._lock:
            if config.group_name in self.groups:
                raise ValueError(f"Failover group '{config.group_name}' already exists")

            group = FailoverGroup(config)
            self.groups[config.group_name] = group

            logger.info(f"Created failover group: {config.group_name}")
            return group

    def get_group(self, group_name: str) -> Optional[FailoverGroup]:
        """Get a failover group by name."""
        return self.groups.get(group_name)

    def remove_group(self, group_name: str) -> bool:
        """Remove a failover group."""
        with self._lock:
            if group_name in self.groups:
                group = self.groups[group_name]
                # Stop health monitoring
                asyncio.create_task(group.stop_health_monitoring())
                del self.groups[group_name]
                logger.info(f"Removed failover group: {group_name}")
                return True
            return False

    def list_groups(self) -> List[str]:
        """List all failover group names."""
        return list(self.groups.keys())

    async def get_connector_for_request(
        self,
        group_name: str,
        capabilities: Optional[Set[str]] = None
    ) -> Optional[str]:
        """Get an available connector for handling a request."""
        group = self.get_group(group_name)
        if not group:
            return None

        return await group.get_active_connector(capabilities)

    def get_all_group_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status for all failover groups."""
        with self._lock:
            return {name: group.get_group_status() for name, group in self.groups.items()}

    async def start_all_monitoring(self) -> None:
        """Start health monitoring for all groups."""
        tasks = []
        for group in self.groups.values():
            task = asyncio.create_task(group.start_health_monitoring())
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks)

    async def stop_all_monitoring(self) -> None:
        """Stop health monitoring for all groups."""
        tasks = []
        for group in self.groups.values():
            task = asyncio.create_task(group.stop_health_monitoring())
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks)


# Global failover manager instance
_failover_manager: Optional[FailoverManager] = None


def get_failover_manager() -> FailoverManager:
    """Get the global failover manager instance."""
    global _failover_manager
    if _failover_manager is None:
        _failover_manager = FailoverManager()
    return _failover_manager