"""
Core load balancer engine for Nova Forge multi-agent orchestration.

Implements multiple load balancing strategies with real-time agent monitoring
and intelligent routing decisions based on agent health and capacity.
"""

from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import logging
from datetime import datetime, timedelta
import heapq
import threading
from collections import defaultdict, deque
import statistics

logger = logging.getLogger(__name__)


class LoadBalancingStrategy(Enum):
    """Available load balancing strategies."""
    ROUND_ROBIN = "round_robin"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    LEAST_CONNECTIONS = "least_connections"
    LEAST_RESPONSE_TIME = "least_response_time"
    RESOURCE_AWARE = "resource_aware"
    CAPABILITY_BASED = "capability_based"
    HEALTH_BASED = "health_based"
    ADAPTIVE = "adaptive"


class AgentStatus(Enum):
    """Agent status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    OVERLOADED = "overloaded"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


@dataclass
class AgentLoadMetrics:
    """Comprehensive agent load and performance metrics."""
    agent_id: str
    current_load: float  # 0.0 to 1.0
    active_connections: int
    total_requests: int
    successful_requests: int
    failed_requests: int
    average_response_time: float  # milliseconds
    cpu_usage: float  # 0.0 to 1.0
    memory_usage: float  # 0.0 to 1.0
    queue_depth: int
    capabilities: List[str]
    last_heartbeat: datetime
    status: AgentStatus = AgentStatus.UNKNOWN
    error_rate: float = field(init=False)
    success_rate: float = field(init=False)
    health_score: float = field(init=False)

    def __post_init__(self):
        """Calculate derived metrics."""
        total = self.successful_requests + self.failed_requests
        self.error_rate = self.failed_requests / max(total, 1)
        self.success_rate = self.successful_requests / max(total, 1)
        self.health_score = self._calculate_health_score()

    def _calculate_health_score(self) -> float:
        """Calculate overall health score (0.0 to 1.0)."""
        # Weight factors for health calculation
        load_factor = 1.0 - self.current_load
        success_factor = self.success_rate
        response_factor = max(0, 1.0 - (self.average_response_time / 5000))  # 5s baseline
        resource_factor = 1.0 - max(self.cpu_usage, self.memory_usage)
        queue_factor = max(0, 1.0 - (self.queue_depth / 100))  # 100 baseline

        # Weighted health score
        health = (
            load_factor * 0.25 +
            success_factor * 0.25 +
            response_factor * 0.20 +
            resource_factor * 0.20 +
            queue_factor * 0.10
        )

        return max(0.0, min(1.0, health))


@dataclass
class LoadBalancingDecision:
    """Result of load balancing decision."""
    selected_agent: str
    strategy_used: LoadBalancingStrategy
    decision_time: datetime
    selection_reason: str
    agent_load_before: float
    agent_load_after: float
    confidence_score: float
    alternative_agents: List[str] = field(default_factory=list)


@dataclass
class LoadBalancingConfig:
    """Configuration for load balancing behavior."""
    strategy: LoadBalancingStrategy = LoadBalancingStrategy.ADAPTIVE
    health_threshold: float = 0.3  # Minimum health score
    max_load_threshold: float = 0.9  # Maximum load before considering overloaded
    response_time_threshold: float = 2000  # Max response time in ms
    circuit_breaker_threshold: int = 5  # Failed requests before circuit break
    adaptive_window_size: int = 100  # Window for adaptive decisions
    rebalancing_interval: float = 30.0  # Seconds between rebalancing
    enable_predictive_scaling: bool = True
    enable_auto_failover: bool = True


class LoadBalancer:
    """
    Advanced load balancer for Nova Forge multi-agent orchestration.

    Provides intelligent load distribution across available agents using
    multiple strategies and real-time performance monitoring.
    """

    def __init__(self, config: Optional[LoadBalancingConfig] = None):
        self.config = config or LoadBalancingConfig()
        self.agent_metrics: Dict[str, AgentLoadMetrics] = {}
        self.decision_history: deque = deque(maxlen=1000)
        self.strategy_performance: Dict[LoadBalancingStrategy, float] = defaultdict(float)
        self.current_weights: Dict[str, float] = {}
        self.round_robin_index: int = 0
        self.circuit_breakers: Dict[str, int] = defaultdict(int)
        self.last_rebalance: float = 0
        self.performance_window: deque = deque(maxlen=self.config.adaptive_window_size)
        self._lock = threading.RLock()

    async def select_agent(self,
                          required_capabilities: Optional[List[str]] = None,
                          task_priority: float = 1.0,
                          expected_duration: Optional[float] = None) -> Optional[LoadBalancingDecision]:
        """
        Select the best agent for a given task.

        Args:
            required_capabilities: Capabilities needed for the task
            task_priority: Priority level (1.0 = normal, higher = more important)
            expected_duration: Expected task duration in seconds

        Returns:
            LoadBalancingDecision with selected agent and reasoning
        """
        try:
            with self._lock:
                # Filter available agents
                available_agents = await self._get_available_agents(required_capabilities)

                if not available_agents:
                    logger.warning("No available agents for task")
                    return None

                # Select strategy
                strategy = await self._select_strategy(available_agents, task_priority)

                # Make selection
                decision = await self._execute_strategy(
                    strategy,
                    available_agents,
                    task_priority,
                    expected_duration
                )

                if decision:
                    # Update metrics
                    await self._update_agent_load(decision.selected_agent, expected_duration)
                    self.decision_history.append(decision)

                    # Track strategy performance
                    self.performance_window.append((strategy, time.time()))

                return decision

        except Exception as e:
            logger.error(f"Error selecting agent: {e}")
            return None

    async def update_agent_metrics(self, agent_id: str, metrics: AgentLoadMetrics) -> None:
        """Update metrics for a specific agent."""
        with self._lock:
            self.agent_metrics[agent_id] = metrics

            # Update circuit breaker
            if metrics.error_rate > 0.1:  # 10% error rate threshold
                self.circuit_breakers[agent_id] += 1
            else:
                self.circuit_breakers[agent_id] = max(0, self.circuit_breakers[agent_id] - 1)

            # Trigger rebalancing if needed
            if time.time() - self.last_rebalance > self.config.rebalancing_interval:
                await self._rebalance_agents()

    async def remove_agent(self, agent_id: str) -> None:
        """Remove an agent from load balancing."""
        with self._lock:
            self.agent_metrics.pop(agent_id, None)
            self.current_weights.pop(agent_id, None)
            self.circuit_breakers.pop(agent_id, None)

    async def get_load_distribution(self) -> Dict[str, float]:
        """Get current load distribution across agents."""
        with self._lock:
            return {
                agent_id: metrics.current_load
                for agent_id, metrics in self.agent_metrics.items()
            }

    async def get_health_status(self) -> Dict[str, Dict[str, Any]]:
        """Get comprehensive health status for all agents."""
        with self._lock:
            status = {}
            for agent_id, metrics in self.agent_metrics.items():
                status[agent_id] = {
                    'health_score': metrics.health_score,
                    'status': metrics.status.value,
                    'current_load': metrics.current_load,
                    'active_connections': metrics.active_connections,
                    'average_response_time': metrics.average_response_time,
                    'error_rate': metrics.error_rate,
                    'circuit_breaker_failures': self.circuit_breakers.get(agent_id, 0),
                    'last_heartbeat': metrics.last_heartbeat.isoformat()
                }
            return status

    async def _get_available_agents(self, required_capabilities: Optional[List[str]] = None) -> List[str]:
        """Get list of available agents matching requirements."""
        available = []

        for agent_id, metrics in self.agent_metrics.items():
            # Check circuit breaker
            if self.circuit_breakers.get(agent_id, 0) >= self.config.circuit_breaker_threshold:
                continue

            # Check health threshold
            if metrics.health_score < self.config.health_threshold:
                continue

            # Check load threshold
            if metrics.current_load > self.config.max_load_threshold:
                continue

            # Check capabilities
            if required_capabilities:
                if not all(cap in metrics.capabilities for cap in required_capabilities):
                    continue

            # Check heartbeat freshness
            if (datetime.now() - metrics.last_heartbeat).total_seconds() > 60:
                continue

            available.append(agent_id)

        return available

    async def _select_strategy(self, available_agents: List[str], task_priority: float) -> LoadBalancingStrategy:
        """Select the best load balancing strategy for current conditions."""
        if self.config.strategy != LoadBalancingStrategy.ADAPTIVE:
            return self.config.strategy

        # Adaptive strategy selection based on system state
        total_load = sum(self.agent_metrics[agent_id].current_load for agent_id in available_agents)
        avg_load = total_load / len(available_agents)

        # High load - use least connections
        if avg_load > 0.7:
            return LoadBalancingStrategy.LEAST_CONNECTIONS

        # High priority task - use capability-based
        if task_priority > 2.0:
            return LoadBalancingStrategy.CAPABILITY_BASED

        # Uneven load distribution - use weighted round robin
        load_variance = statistics.variance([
            self.agent_metrics[agent_id].current_load for agent_id in available_agents
        ])
        if load_variance > 0.2:
            return LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN

        # Default to health-based
        return LoadBalancingStrategy.HEALTH_BASED

    async def _execute_strategy(self,
                               strategy: LoadBalancingStrategy,
                               available_agents: List[str],
                               task_priority: float,
                               expected_duration: Optional[float]) -> Optional[LoadBalancingDecision]:
        """Execute the selected load balancing strategy."""
        if strategy == LoadBalancingStrategy.ROUND_ROBIN:
            return await self._round_robin_selection(available_agents)
        elif strategy == LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN:
            return await self._weighted_round_robin_selection(available_agents)
        elif strategy == LoadBalancingStrategy.LEAST_CONNECTIONS:
            return await self._least_connections_selection(available_agents)
        elif strategy == LoadBalancingStrategy.LEAST_RESPONSE_TIME:
            return await self._least_response_time_selection(available_agents)
        elif strategy == LoadBalancingStrategy.RESOURCE_AWARE:
            return await self._resource_aware_selection(available_agents, expected_duration)
        elif strategy == LoadBalancingStrategy.CAPABILITY_BASED:
            return await self._capability_based_selection(available_agents, task_priority)
        elif strategy == LoadBalancingStrategy.HEALTH_BASED:
            return await self._health_based_selection(available_agents)
        else:
            # Fallback to round robin
            return await self._round_robin_selection(available_agents)

    async def _round_robin_selection(self, available_agents: List[str]) -> LoadBalancingDecision:
        """Simple round-robin selection."""
        selected = available_agents[self.round_robin_index % len(available_agents)]
        self.round_robin_index += 1

        metrics = self.agent_metrics[selected]
        return LoadBalancingDecision(
            selected_agent=selected,
            strategy_used=LoadBalancingStrategy.ROUND_ROBIN,
            decision_time=datetime.now(),
            selection_reason="Round-robin rotation",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=0.5
        )

    async def _weighted_round_robin_selection(self, available_agents: List[str]) -> LoadBalancingDecision:
        """Weighted round-robin based on agent health scores."""
        # Calculate weights based on health scores
        weights = []
        for agent_id in available_agents:
            health_score = self.agent_metrics[agent_id].health_score
            weight = max(1, int(health_score * 10))  # 1-10 weight
            weights.extend([agent_id] * weight)

        selected = weights[self.round_robin_index % len(weights)]
        self.round_robin_index += 1

        metrics = self.agent_metrics[selected]
        return LoadBalancingDecision(
            selected_agent=selected,
            strategy_used=LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN,
            decision_time=datetime.now(),
            selection_reason=f"Weighted by health score: {metrics.health_score:.2f}",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=metrics.health_score
        )

    async def _least_connections_selection(self, available_agents: List[str]) -> LoadBalancingDecision:
        """Select agent with least active connections."""
        selected = min(
            available_agents,
            key=lambda agent_id: self.agent_metrics[agent_id].active_connections
        )

        metrics = self.agent_metrics[selected]
        return LoadBalancingDecision(
            selected_agent=selected,
            strategy_used=LoadBalancingStrategy.LEAST_CONNECTIONS,
            decision_time=datetime.now(),
            selection_reason=f"Least connections: {metrics.active_connections}",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=1.0 - (metrics.active_connections / 100)
        )

    async def _least_response_time_selection(self, available_agents: List[str]) -> LoadBalancingDecision:
        """Select agent with best response time."""
        selected = min(
            available_agents,
            key=lambda agent_id: self.agent_metrics[agent_id].average_response_time
        )

        metrics = self.agent_metrics[selected]
        return LoadBalancingDecision(
            selected_agent=selected,
            strategy_used=LoadBalancingStrategy.LEAST_RESPONSE_TIME,
            decision_time=datetime.now(),
            selection_reason=f"Best response time: {metrics.average_response_time:.0f}ms",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=max(0, 1.0 - (metrics.average_response_time / 5000))
        )

    async def _resource_aware_selection(self, available_agents: List[str], expected_duration: Optional[float]) -> LoadBalancingDecision:
        """Select agent based on resource availability."""
        best_agent = None
        best_score = float('-inf')

        for agent_id in available_agents:
            metrics = self.agent_metrics[agent_id]

            # Calculate resource utilization score
            cpu_score = 1.0 - metrics.cpu_usage
            memory_score = 1.0 - metrics.memory_usage
            load_score = 1.0 - metrics.current_load

            # Weight by expected impact
            duration_factor = 1.0
            if expected_duration:
                duration_factor = min(2.0, expected_duration / 60)  # Cap at 2x for 1+ minute tasks

            resource_score = (cpu_score + memory_score + load_score) / 3.0 / duration_factor

            if resource_score > best_score:
                best_score = resource_score
                best_agent = agent_id

        metrics = self.agent_metrics[best_agent]
        return LoadBalancingDecision(
            selected_agent=best_agent,
            strategy_used=LoadBalancingStrategy.RESOURCE_AWARE,
            decision_time=datetime.now(),
            selection_reason=f"Best resource availability: {best_score:.2f}",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=best_score
        )

    async def _capability_based_selection(self, available_agents: List[str], task_priority: float) -> LoadBalancingDecision:
        """Select agent based on capabilities and performance."""
        # For now, select the agent with highest health score
        # In a real implementation, this would match specific capabilities
        selected = max(
            available_agents,
            key=lambda agent_id: self.agent_metrics[agent_id].health_score
        )

        metrics = self.agent_metrics[selected]
        return LoadBalancingDecision(
            selected_agent=selected,
            strategy_used=LoadBalancingStrategy.CAPABILITY_BASED,
            decision_time=datetime.now(),
            selection_reason=f"Best capability match with health: {metrics.health_score:.2f}",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=metrics.health_score * (task_priority / 2.0)
        )

    async def _health_based_selection(self, available_agents: List[str]) -> LoadBalancingDecision:
        """Select agent with best overall health score."""
        selected = max(
            available_agents,
            key=lambda agent_id: self.agent_metrics[agent_id].health_score
        )

        metrics = self.agent_metrics[selected]
        return LoadBalancingDecision(
            selected_agent=selected,
            strategy_used=LoadBalancingStrategy.HEALTH_BASED,
            decision_time=datetime.now(),
            selection_reason=f"Best health score: {metrics.health_score:.2f}",
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=metrics.health_score
        )

    async def _update_agent_load(self, agent_id: str, expected_duration: Optional[float]) -> None:
        """Update agent load after task assignment."""
        if agent_id in self.agent_metrics:
            # Estimate load increase
            load_increase = 0.1  # Base increase
            if expected_duration:
                load_increase = min(0.3, expected_duration / 300)  # Cap at 0.3 for 5+ minute tasks

            self.agent_metrics[agent_id].current_load = min(
                1.0,
                self.agent_metrics[agent_id].current_load + load_increase
            )
            self.agent_metrics[agent_id].active_connections += 1

    async def _rebalance_agents(self) -> None:
        """Rebalance load across agents if needed."""
        self.last_rebalance = time.time()

        # Calculate load variance
        loads = [metrics.current_load for metrics in self.agent_metrics.values()]
        if not loads:
            return

        variance = statistics.variance(loads)
        if variance > 0.3:  # High variance threshold
            logger.info(f"High load variance detected: {variance:.3f}, considering rebalancing")

            # In a production system, this would trigger actual task migration
            # For now, we just log the detection

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics for the load balancer."""
        with self._lock:
            # Strategy usage stats
            strategy_counts = defaultdict(int)
            for decision in self.decision_history:
                strategy_counts[decision.strategy_used.value] += 1

            # Agent selection stats
            agent_counts = defaultdict(int)
            for decision in self.decision_history:
                agent_counts[decision.selected_agent] += 1

            # Average confidence scores
            if self.decision_history:
                avg_confidence = statistics.mean(d.confidence_score for d in self.decision_history)
            else:
                avg_confidence = 0.0

            return {
                'total_decisions': len(self.decision_history),
                'strategy_usage': dict(strategy_counts),
                'agent_selection_counts': dict(agent_counts),
                'average_confidence': avg_confidence,
                'active_agents': len(self.agent_metrics),
                'circuit_breaker_triggers': sum(self.circuit_breakers.values()),
                'load_balancer_config': {
                    'strategy': self.config.strategy.value,
                    'health_threshold': self.config.health_threshold,
                    'max_load_threshold': self.config.max_load_threshold
                }
            }