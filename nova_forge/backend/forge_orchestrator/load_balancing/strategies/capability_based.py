"""
Capability-based load balancing strategy implementation.

Routes requests based on agent capabilities and specializations,
ensuring optimal matching between task requirements and agent skills.
"""

from typing import List, Optional, Dict, Set
from datetime import datetime
import statistics

from ..load_balancer import AgentLoadMetrics, LoadBalancingDecision, LoadBalancingStrategy


class CapabilityBasedStrategy:
    """
    Capability-based load balancing strategy.

    Routes requests to agents with the best capability match and performance
    for the specific task requirements.
    """

    def __init__(self,
                 capability_weight: float = 0.6,
                 performance_weight: float = 0.4):
        self.capability_weight = capability_weight
        self.performance_weight = performance_weight
        self.capability_performance_cache: Dict[str, Dict[str, float]] = {}

    async def select_agent(self,
                          available_agents: List[str],
                          agent_metrics: Dict[str, AgentLoadMetrics],
                          required_capabilities: Optional[List[str]] = None,
                          task_complexity: float = 1.0,
                          **kwargs) -> Optional[LoadBalancingDecision]:
        """
        Select agent based on capability matching and performance.

        Args:
            available_agents: List of available agent IDs
            agent_metrics: Current metrics for all agents
            required_capabilities: List of required capabilities
            task_complexity: Task complexity factor (1.0 = normal)
            **kwargs: Additional parameters

        Returns:
            LoadBalancingDecision with selected agent
        """
        if not available_agents:
            return None

        required_capabilities = required_capabilities or []

        best_agent = None
        best_score = float('-inf')
        selection_reason = ""

        for agent_id in available_agents:
            metrics = agent_metrics.get(agent_id)
            if not metrics:
                continue

            # Calculate capability match score
            capability_score = await self._calculate_capability_match(
                agent_id, metrics.capabilities, required_capabilities
            )

            # Skip agents that don't meet minimum requirements
            if required_capabilities and capability_score == 0:
                continue

            # Calculate performance score
            performance_score = await self._calculate_performance_score(
                metrics, task_complexity
            )

            # Combined score
            total_score = (
                capability_score * self.capability_weight +
                performance_score * self.performance_weight
            )

            if total_score > best_score:
                best_score = total_score
                best_agent = agent_id
                selection_reason = f"Best capability match: {capability_score:.2f}, performance: {performance_score:.2f}"

        if not best_agent:
            return None

        metrics = agent_metrics[best_agent]

        return LoadBalancingDecision(
            selected_agent=best_agent,
            strategy_used=LoadBalancingStrategy.CAPABILITY_BASED,
            decision_time=datetime.now(),
            selection_reason=selection_reason,
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + (0.1 * task_complexity),
            confidence_score=min(1.0, best_score),
            alternative_agents=await self._get_alternative_agents(
                available_agents, agent_metrics, required_capabilities, best_agent
            )
        )

    async def _calculate_capability_match(self,
                                        agent_id: str,
                                        agent_capabilities: List[str],
                                        required_capabilities: List[str]) -> float:
        """Calculate how well agent capabilities match requirements."""
        if not required_capabilities:
            return 1.0  # No specific requirements

        if not agent_capabilities:
            return 0.0  # Agent has no capabilities

        agent_caps = set(agent_capabilities)
        required_caps = set(required_capabilities)

        # Check for exact matches
        exact_matches = len(required_caps.intersection(agent_caps))

        if exact_matches == 0:
            return 0.0  # No matching capabilities

        # Calculate match ratio
        match_ratio = exact_matches / len(required_caps)

        # Bonus for having additional relevant capabilities
        extra_caps = len(agent_caps) - exact_matches
        extra_bonus = min(0.2, extra_caps * 0.05)  # Max 20% bonus

        # Check for specialized capabilities performance
        specialization_bonus = await self._get_specialization_bonus(
            agent_id, required_capabilities
        )

        return min(1.0, match_ratio + extra_bonus + specialization_bonus)

    async def _calculate_performance_score(self,
                                         metrics: AgentLoadMetrics,
                                         task_complexity: float) -> float:
        """Calculate agent performance score adjusted for task complexity."""
        # Base performance factors
        health_score = metrics.health_score
        load_score = 1.0 - metrics.current_load
        response_score = max(0, 1.0 - (metrics.average_response_time / 5000))  # 5s baseline
        success_score = metrics.success_rate

        # Weight factors differently based on task complexity
        if task_complexity > 1.5:  # High complexity tasks
            # Prioritize health and success rate
            performance = (
                health_score * 0.4 +
                success_score * 0.3 +
                load_score * 0.2 +
                response_score * 0.1
            )
        elif task_complexity < 0.7:  # Low complexity tasks
            # Prioritize availability and speed
            performance = (
                load_score * 0.4 +
                response_score * 0.3 +
                health_score * 0.2 +
                success_score * 0.1
            )
        else:  # Normal complexity
            # Balanced weighting
            performance = (
                health_score * 0.3 +
                load_score * 0.3 +
                success_score * 0.25 +
                response_score * 0.15
            )

        return performance

    async def _get_specialization_bonus(self,
                                      agent_id: str,
                                      required_capabilities: List[str]) -> float:
        """Get specialization bonus based on historical performance."""
        if agent_id not in self.capability_performance_cache:
            return 0.0

        agent_cache = self.capability_performance_cache[agent_id]
        bonus = 0.0

        for capability in required_capabilities:
            if capability in agent_cache:
                # Historical performance with this capability
                perf = agent_cache[capability]
                bonus += min(0.1, perf * 0.05)  # Max 10% bonus per capability

        return min(0.3, bonus)  # Max 30% total specialization bonus

    async def _get_alternative_agents(self,
                                    available_agents: List[str],
                                    agent_metrics: Dict[str, AgentLoadMetrics],
                                    required_capabilities: Optional[List[str]],
                                    primary_agent: str) -> List[str]:
        """Get alternative agents ranked by capability match."""
        alternatives = []

        for agent_id in available_agents:
            if agent_id == primary_agent:
                continue

            metrics = agent_metrics.get(agent_id)
            if not metrics:
                continue

            capability_score = await self._calculate_capability_match(
                agent_id, metrics.capabilities, required_capabilities or []
            )

            if capability_score > 0:
                alternatives.append((agent_id, capability_score))

        # Sort by capability score and return top alternatives
        alternatives.sort(key=lambda x: x[1], reverse=True)
        return [agent_id for agent_id, _ in alternatives[:3]]

    def update_capability_performance(self,
                                    agent_id: str,
                                    capability: str,
                                    performance_score: float) -> None:
        """Update historical performance for an agent's capability."""
        if agent_id not in self.capability_performance_cache:
            self.capability_performance_cache[agent_id] = {}

        current_score = self.capability_performance_cache[agent_id].get(capability, 0.5)

        # Exponential moving average
        alpha = 0.2
        new_score = alpha * performance_score + (1 - alpha) * current_score

        self.capability_performance_cache[agent_id][capability] = new_score

    def get_capability_analysis(self,
                              agent_metrics: Dict[str, AgentLoadMetrics]) -> Dict[str, any]:
        """Analyze capability coverage across all agents."""
        all_capabilities: Set[str] = set()
        agent_capabilities: Dict[str, Set[str]] = {}

        # Collect all capabilities
        for agent_id, metrics in agent_metrics.items():
            caps = set(metrics.capabilities)
            all_capabilities.update(caps)
            agent_capabilities[agent_id] = caps

        # Analyze coverage
        capability_coverage = {}
        for capability in all_capabilities:
            agents_with_cap = [
                agent_id for agent_id, caps in agent_capabilities.items()
                if capability in caps
            ]

            capability_coverage[capability] = {
                'agent_count': len(agents_with_cap),
                'agents': agents_with_cap,
                'coverage_percentage': len(agents_with_cap) / len(agent_metrics) * 100
            }

        # Find capability gaps (single points of failure)
        critical_capabilities = [
            cap for cap, info in capability_coverage.items()
            if info['agent_count'] == 1
        ]

        # Find redundant capabilities
        redundant_capabilities = [
            cap for cap, info in capability_coverage.items()
            if info['coverage_percentage'] > 75  # More than 75% of agents
        ]

        return {
            'total_capabilities': len(all_capabilities),
            'capability_coverage': capability_coverage,
            'critical_capabilities': critical_capabilities,
            'redundant_capabilities': redundant_capabilities,
            'average_capabilities_per_agent': statistics.mean(
                len(caps) for caps in agent_capabilities.values()
            ) if agent_capabilities else 0,
            'capability_performance_cache': self.capability_performance_cache
        }

    def set_weights(self, capability_weight: float, performance_weight: float) -> None:
        """Update the weighting between capability matching and performance."""
        if capability_weight + performance_weight != 1.0:
            raise ValueError("Weights must sum to 1.0")

        self.capability_weight = capability_weight
        self.performance_weight = performance_weight

    def get_strategy_info(self) -> dict:
        """Get information about this strategy."""
        return {
            'name': 'Capability Based',
            'description': 'Routes based on agent capabilities and specialization',
            'best_for': 'Heterogeneous agents with different specializations',
            'complexity': 'O(n*m) where n=agents, m=capabilities',
            'fairness': 'Based on capability match',
            'performance_awareness': 'High',
            'capability_weight': self.capability_weight,
            'performance_weight': self.performance_weight,
            'cached_specializations': len(self.capability_performance_cache)
        }