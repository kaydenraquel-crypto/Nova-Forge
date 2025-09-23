"""
Routing engine for Nova Forge load balancer.

Provides intelligent routing decisions based on agent health, capabilities,
and performance metrics with support for multiple routing strategies.
"""

from typing import Dict, List, Optional, Tuple, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import logging
from datetime import datetime, timedelta
import statistics
import random
from collections import defaultdict, deque

from .load_balancer import AgentLoadMetrics, LoadBalancingDecision, AgentStatus
from .agent_monitor import AgentHealthStatus

logger = logging.getLogger(__name__)


class RoutingStrategy(Enum):
    """Available routing strategies."""
    PERFORMANCE_BASED = "performance_based"
    HEALTH_BASED = "health_based"
    GEOGRAPHIC = "geographic"
    CAPABILITY_MATCH = "capability_match"
    COST_OPTIMIZED = "cost_optimized"
    LATENCY_OPTIMIZED = "latency_optimized"
    FAILOVER = "failover"
    CANARY = "canary"


class RoutingPriority(Enum):
    """Routing decision priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class RoutingDecision:
    """Result of a routing decision."""
    selected_agent: str
    strategy_used: RoutingStrategy
    confidence_score: float  # 0.0 to 1.0
    decision_time: datetime
    routing_reason: str
    backup_agents: List[str] = field(default_factory=list)
    estimated_completion_time: Optional[timedelta] = None
    risk_assessment: Optional[str] = None


@dataclass
class RoutingRule:
    """Custom routing rule."""
    name: str
    condition: Callable[[Dict[str, Any]], bool]
    target_agents: List[str]
    priority: int
    enabled: bool = True


@dataclass
class GeographicRegion:
    """Geographic region definition for routing."""
    region_id: str
    region_name: str
    agents: List[str]
    latency_penalty: float = 0.0  # Additional latency in ms
    cost_multiplier: float = 1.0


@dataclass
class RoutingConfig:
    """Configuration for routing engine."""
    default_strategy: RoutingStrategy = RoutingStrategy.PERFORMANCE_BASED
    enable_failover: bool = True
    enable_circuit_breaker: bool = True
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: float = 60.0  # seconds
    health_weight: float = 0.4
    performance_weight: float = 0.3
    capacity_weight: float = 0.3
    enable_sticky_sessions: bool = False
    session_timeout: float = 3600.0  # seconds
    canary_percentage: float = 0.05  # 5% for canary routing


class RoutingEngine:
    """
    Intelligent routing engine for Nova Forge load balancer.

    Makes routing decisions based on multiple factors including agent health,
    performance, capabilities, and custom routing rules.
    """

    def __init__(self, config: Optional[RoutingConfig] = None):
        self.config = config or RoutingConfig()
        self.agent_metrics: Dict[str, AgentLoadMetrics] = {}
        self.routing_history: deque = deque(maxlen=10000)
        self.circuit_breakers: Dict[str, Dict[str, Any]] = {}
        self.sticky_sessions: Dict[str, Tuple[str, datetime]] = {}
        self.custom_rules: List[RoutingRule] = []
        self.geographic_regions: Dict[str, GeographicRegion] = {}
        self.canary_agents: Set[str] = set()
        self.performance_cache: Dict[str, Dict[str, float]] = defaultdict(dict)
        self.routing_weights: Dict[str, float] = {}

    async def route_request(self,
                           task_id: str,
                           required_capabilities: Optional[List[str]] = None,
                           priority: RoutingPriority = RoutingPriority.NORMAL,
                           client_region: Optional[str] = None,
                           session_id: Optional[str] = None,
                           task_metadata: Optional[Dict[str, Any]] = None) -> Optional[RoutingDecision]:
        """
        Route a request to the best available agent.

        Args:
            task_id: Unique identifier for the task
            required_capabilities: Required agent capabilities
            priority: Task priority level
            client_region: Client's geographic region
            session_id: Session ID for sticky routing
            task_metadata: Additional task metadata

        Returns:
            RoutingDecision with selected agent and reasoning
        """
        try:
            start_time = time.time()

            # Check sticky sessions first
            if session_id and self.config.enable_sticky_sessions:
                sticky_agent = await self._check_sticky_session(session_id)
                if sticky_agent and await self._is_agent_available(sticky_agent, required_capabilities):
                    return RoutingDecision(
                        selected_agent=sticky_agent,
                        strategy_used=RoutingStrategy.PERFORMANCE_BASED,  # Maintain consistency
                        confidence_score=0.8,
                        decision_time=datetime.now(),
                        routing_reason=f"Sticky session routing to {sticky_agent}"
                    )

            # Apply custom routing rules
            rule_result = await self._apply_custom_rules(task_metadata or {})
            if rule_result:
                return rule_result

            # Get available agents
            available_agents = await self._get_available_agents(required_capabilities)
            if not available_agents:
                logger.warning(f"No available agents for task {task_id}")
                return None

            # Apply circuit breakers
            available_agents = await self._filter_circuit_breakers(available_agents)
            if not available_agents:
                logger.warning(f"All agents circuit broken for task {task_id}")
                return None

            # Select routing strategy
            strategy = await self._select_routing_strategy(
                priority, client_region, len(available_agents), task_metadata
            )

            # Execute routing strategy
            decision = await self._execute_routing_strategy(
                strategy, available_agents, task_id, priority, client_region, task_metadata
            )

            if decision:
                # Update sticky session if configured
                if session_id and self.config.enable_sticky_sessions:
                    self.sticky_sessions[session_id] = (decision.selected_agent, datetime.now())

                # Record decision
                self.routing_history.append(decision)

                # Update performance metrics
                decision_time = time.time() - start_time
                await self._update_routing_performance(strategy, decision_time, True)

            return decision

        except Exception as e:
            logger.error(f"Error routing request {task_id}: {e}")
            await self._update_routing_performance(self.config.default_strategy, 0, False)
            return None

    async def update_agent_metrics(self, agent_id: str, metrics: AgentLoadMetrics) -> None:
        """Update metrics for routing decisions."""
        self.agent_metrics[agent_id] = metrics

        # Update performance cache
        self.performance_cache[agent_id]['health_score'] = metrics.health_score
        self.performance_cache[agent_id]['response_time'] = metrics.average_response_time
        self.performance_cache[agent_id]['load'] = metrics.current_load
        self.performance_cache[agent_id]['success_rate'] = metrics.success_rate

    async def add_custom_rule(self, rule: RoutingRule) -> None:
        """Add a custom routing rule."""
        self.custom_rules.append(rule)
        self.custom_rules.sort(key=lambda r: r.priority, reverse=True)

    async def remove_custom_rule(self, rule_name: str) -> bool:
        """Remove a custom routing rule."""
        initial_count = len(self.custom_rules)
        self.custom_rules = [rule for rule in self.custom_rules if rule.name != rule_name]
        return len(self.custom_rules) < initial_count

    async def add_geographic_region(self, region: GeographicRegion) -> None:
        """Add a geographic region for routing."""
        self.geographic_regions[region.region_id] = region

    async def set_canary_agents(self, agent_ids: List[str], percentage: float = 0.05) -> None:
        """Set agents for canary deployments."""
        self.canary_agents = set(agent_ids)
        self.config.canary_percentage = percentage

    async def get_routing_statistics(self) -> Dict[str, Any]:
        """Get comprehensive routing statistics."""
        if not self.routing_history:
            return {'error': 'No routing history available'}

        # Strategy usage
        strategy_counts = defaultdict(int)
        for decision in self.routing_history:
            strategy_counts[decision.strategy_used.value] += 1

        # Agent usage
        agent_counts = defaultdict(int)
        for decision in self.routing_history:
            agent_counts[decision.selected_agent] += 1

        # Success rates
        recent_decisions = list(self.routing_history)[-1000:]
        avg_confidence = statistics.mean(d.confidence_score for d in recent_decisions)

        # Circuit breaker status
        active_circuit_breakers = sum(
            1 for cb in self.circuit_breakers.values()
            if cb.get('active', False)
        )

        return {
            'total_routing_decisions': len(self.routing_history),
            'strategy_distribution': dict(strategy_counts),
            'agent_distribution': dict(agent_counts),
            'average_confidence_score': avg_confidence,
            'active_circuit_breakers': active_circuit_breakers,
            'active_sticky_sessions': len(self.sticky_sessions),
            'canary_agents': list(self.canary_agents),
            'custom_rules': len(self.custom_rules),
            'geographic_regions': len(self.geographic_regions)
        }

    async def _check_sticky_session(self, session_id: str) -> Optional[str]:
        """Check if there's a valid sticky session."""
        if session_id not in self.sticky_sessions:
            return None

        agent_id, timestamp = self.sticky_sessions[session_id]

        # Check if session is still valid
        if (datetime.now() - timestamp).total_seconds() > self.config.session_timeout:
            del self.sticky_sessions[session_id]
            return None

        return agent_id

    async def _is_agent_available(self, agent_id: str, required_capabilities: Optional[List[str]] = None) -> bool:
        """Check if an agent is available for routing."""
        if agent_id not in self.agent_metrics:
            return False

        metrics = self.agent_metrics[agent_id]

        # Check basic availability
        if metrics.status != AgentStatus.HEALTHY:
            return False

        # Check capabilities
        if required_capabilities:
            if not all(cap in metrics.capabilities for cap in required_capabilities):
                return False

        # Check circuit breaker
        if self.config.enable_circuit_breaker:
            cb_key = agent_id
            if cb_key in self.circuit_breakers and self.circuit_breakers[cb_key].get('active', False):
                # Check if circuit breaker timeout has passed
                cb_time = self.circuit_breakers[cb_key].get('timestamp', datetime.min)
                if (datetime.now() - cb_time).total_seconds() < self.config.circuit_breaker_timeout:
                    return False
                else:
                    # Reset circuit breaker
                    self.circuit_breakers[cb_key]['active'] = False

        return True

    async def _get_available_agents(self, required_capabilities: Optional[List[str]] = None) -> List[str]:
        """Get list of available agents."""
        available = []

        for agent_id, metrics in self.agent_metrics.items():
            if await self._is_agent_available(agent_id, required_capabilities):
                available.append(agent_id)

        return available

    async def _filter_circuit_breakers(self, agents: List[str]) -> List[str]:
        """Filter out agents with active circuit breakers."""
        if not self.config.enable_circuit_breaker:
            return agents

        filtered = []
        for agent_id in agents:
            if agent_id not in self.circuit_breakers or not self.circuit_breakers[agent_id].get('active', False):
                filtered.append(agent_id)

        return filtered

    async def _apply_custom_rules(self, task_metadata: Dict[str, Any]) -> Optional[RoutingDecision]:
        """Apply custom routing rules."""
        for rule in self.custom_rules:
            if not rule.enabled:
                continue

            try:
                if rule.condition(task_metadata):
                    # Check if target agents are available
                    available_targets = []
                    for agent_id in rule.target_agents:
                        if await self._is_agent_available(agent_id):
                            available_targets.append(agent_id)

                    if available_targets:
                        # Select best available target
                        selected = max(
                            available_targets,
                            key=lambda a: self.agent_metrics[a].health_score
                        )

                        return RoutingDecision(
                            selected_agent=selected,
                            strategy_used=RoutingStrategy.CAPABILITY_MATCH,
                            confidence_score=0.9,
                            decision_time=datetime.now(),
                            routing_reason=f"Custom rule: {rule.name}"
                        )

            except Exception as e:
                logger.warning(f"Error applying custom rule {rule.name}: {e}")

        return None

    async def _select_routing_strategy(self,
                                     priority: RoutingPriority,
                                     client_region: Optional[str],
                                     available_agents: int,
                                     task_metadata: Optional[Dict[str, Any]]) -> RoutingStrategy:
        """Select the optimal routing strategy."""
        # Critical priority always uses performance-based
        if priority == RoutingPriority.CRITICAL:
            return RoutingStrategy.PERFORMANCE_BASED

        # Geographic routing if region specified
        if client_region and client_region in self.geographic_regions:
            return RoutingStrategy.GEOGRAPHIC

        # Canary routing for applicable requests
        if self.canary_agents and random.random() < self.config.canary_percentage:
            return RoutingStrategy.CANARY

        # Default strategy from config
        return self.config.default_strategy

    async def _execute_routing_strategy(self,
                                      strategy: RoutingStrategy,
                                      available_agents: List[str],
                                      task_id: str,
                                      priority: RoutingPriority,
                                      client_region: Optional[str],
                                      task_metadata: Optional[Dict[str, Any]]) -> Optional[RoutingDecision]:
        """Execute the selected routing strategy."""
        if strategy == RoutingStrategy.PERFORMANCE_BASED:
            return await self._performance_based_routing(available_agents, task_id)
        elif strategy == RoutingStrategy.HEALTH_BASED:
            return await self._health_based_routing(available_agents, task_id)
        elif strategy == RoutingStrategy.GEOGRAPHIC:
            return await self._geographic_routing(available_agents, client_region, task_id)
        elif strategy == RoutingStrategy.CAPABILITY_MATCH:
            return await self._capability_match_routing(available_agents, task_metadata, task_id)
        elif strategy == RoutingStrategy.LATENCY_OPTIMIZED:
            return await self._latency_optimized_routing(available_agents, task_id)
        elif strategy == RoutingStrategy.CANARY:
            return await self._canary_routing(available_agents, task_id)
        else:
            # Fallback to performance-based
            return await self._performance_based_routing(available_agents, task_id)

    async def _performance_based_routing(self, available_agents: List[str], task_id: str) -> RoutingDecision:
        """Route based on overall performance score."""
        best_agent = None
        best_score = float('-inf')

        for agent_id in available_agents:
            metrics = self.agent_metrics[agent_id]

            # Calculate composite performance score
            health_score = metrics.health_score * self.config.health_weight
            performance_score = (1.0 - (metrics.average_response_time / 10000)) * self.config.performance_weight
            capacity_score = (1.0 - metrics.current_load) * self.config.capacity_weight

            total_score = health_score + performance_score + capacity_score

            if total_score > best_score:
                best_score = total_score
                best_agent = agent_id

        return RoutingDecision(
            selected_agent=best_agent,
            strategy_used=RoutingStrategy.PERFORMANCE_BASED,
            confidence_score=min(1.0, best_score),
            decision_time=datetime.now(),
            routing_reason=f"Best performance score: {best_score:.3f}",
            backup_agents=[a for a in available_agents if a != best_agent][:2]
        )

    async def _health_based_routing(self, available_agents: List[str], task_id: str) -> RoutingDecision:
        """Route based on agent health score."""
        best_agent = max(
            available_agents,
            key=lambda a: self.agent_metrics[a].health_score
        )

        health_score = self.agent_metrics[best_agent].health_score

        return RoutingDecision(
            selected_agent=best_agent,
            strategy_used=RoutingStrategy.HEALTH_BASED,
            confidence_score=health_score,
            decision_time=datetime.now(),
            routing_reason=f"Best health score: {health_score:.3f}",
            backup_agents=[a for a in available_agents if a != best_agent][:2]
        )

    async def _geographic_routing(self, available_agents: List[str], client_region: Optional[str], task_id: str) -> RoutingDecision:
        """Route based on geographic proximity."""
        if not client_region or client_region not in self.geographic_regions:
            # Fallback to performance-based
            return await self._performance_based_routing(available_agents, task_id)

        region = self.geographic_regions[client_region]
        region_agents = [a for a in available_agents if a in region.agents]

        if not region_agents:
            # No agents in region, fallback to nearest
            return await self._performance_based_routing(available_agents, task_id)

        # Select best agent in region
        best_agent = max(
            region_agents,
            key=lambda a: self.agent_metrics[a].health_score
        )

        return RoutingDecision(
            selected_agent=best_agent,
            strategy_used=RoutingStrategy.GEOGRAPHIC,
            confidence_score=self.agent_metrics[best_agent].health_score,
            decision_time=datetime.now(),
            routing_reason=f"Geographic routing to region {client_region}",
            backup_agents=[a for a in region_agents if a != best_agent][:2]
        )

    async def _capability_match_routing(self, available_agents: List[str], task_metadata: Optional[Dict[str, Any]], task_id: str) -> RoutingDecision:
        """Route based on capability matching."""
        # For now, route to the healthiest agent
        # In a real implementation, this would match specific capabilities
        return await self._health_based_routing(available_agents, task_id)

    async def _latency_optimized_routing(self, available_agents: List[str], task_id: str) -> RoutingDecision:
        """Route to minimize latency."""
        best_agent = min(
            available_agents,
            key=lambda a: self.agent_metrics[a].average_response_time
        )

        response_time = self.agent_metrics[best_agent].average_response_time

        return RoutingDecision(
            selected_agent=best_agent,
            strategy_used=RoutingStrategy.LATENCY_OPTIMIZED,
            confidence_score=max(0, 1.0 - (response_time / 5000)),  # 5s baseline
            decision_time=datetime.now(),
            routing_reason=f"Lowest response time: {response_time:.0f}ms",
            backup_agents=[a for a in available_agents if a != best_agent][:2]
        )

    async def _canary_routing(self, available_agents: List[str], task_id: str) -> RoutingDecision:
        """Route to canary agents for testing."""
        canary_available = [a for a in available_agents if a in self.canary_agents]

        if not canary_available:
            # No canary agents available, fallback
            return await self._performance_based_routing(available_agents, task_id)

        selected = max(
            canary_available,
            key=lambda a: self.agent_metrics[a].health_score
        )

        return RoutingDecision(
            selected_agent=selected,
            strategy_used=RoutingStrategy.CANARY,
            confidence_score=self.agent_metrics[selected].health_score,
            decision_time=datetime.now(),
            routing_reason="Canary deployment routing",
            backup_agents=[a for a in available_agents if a != selected and a not in self.canary_agents][:2]
        )

    async def _update_routing_performance(self, strategy: RoutingStrategy, decision_time: float, success: bool) -> None:
        """Update performance metrics for routing strategies."""
        # Simple performance tracking
        if strategy.value not in self.routing_weights:
            self.routing_weights[strategy.value] = 1.0

        if success:
            # Reward successful routing with faster decision time
            performance_factor = max(0.1, 1.0 - (decision_time / 0.1))  # 100ms baseline
            self.routing_weights[strategy.value] = min(2.0, self.routing_weights[strategy.value] * 1.01)
        else:
            # Penalize failed routing
            self.routing_weights[strategy.value] = max(0.1, self.routing_weights[strategy.value] * 0.99)