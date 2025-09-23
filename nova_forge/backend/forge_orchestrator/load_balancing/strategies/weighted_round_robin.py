"""
Weighted round-robin load balancing strategy implementation.

Advanced round-robin that considers agent weights based on performance,
capacity, or other factors for more intelligent distribution.
"""

from typing import List, Optional, Dict
import threading
from datetime import datetime

from ..load_balancer import AgentLoadMetrics, LoadBalancingDecision, LoadBalancingStrategy


class WeightedRoundRobinStrategy:
    """
    Weighted round-robin load balancing strategy.

    Distributes requests based on agent weights, giving more capable
    or less loaded agents a higher share of requests.
    """

    def __init__(self, weight_calculation_method: str = "health_based"):
        self.weight_calculation_method = weight_calculation_method
        self.agent_weights: Dict[str, int] = {}
        self.weighted_list: List[str] = []
        self.current_index = 0
        self._lock = threading.Lock()

    async def select_agent(self,
                          available_agents: List[str],
                          agent_metrics: Dict[str, AgentLoadMetrics],
                          **kwargs) -> Optional[LoadBalancingDecision]:
        """
        Select agent using weighted round-robin algorithm.

        Args:
            available_agents: List of available agent IDs
            agent_metrics: Current metrics for all agents
            **kwargs: Additional parameters

        Returns:
            LoadBalancingDecision with selected agent
        """
        if not available_agents:
            return None

        # Update weights and weighted list
        await self._update_weights(available_agents, agent_metrics)

        with self._lock:
            if not self.weighted_list:
                return None

            selected_agent = self.weighted_list[self.current_index % len(self.weighted_list)]
            self.current_index += 1

        # Get agent metrics for decision
        metrics = agent_metrics.get(selected_agent)
        weight = self.agent_weights.get(selected_agent, 1)

        return LoadBalancingDecision(
            selected_agent=selected_agent,
            strategy_used=LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN,
            decision_time=datetime.now(),
            selection_reason=f"Weighted round-robin (weight: {weight})",
            agent_load_before=metrics.current_load if metrics else 0.0,
            agent_load_after=(metrics.current_load + 0.1) if metrics else 0.1,
            confidence_score=min(1.0, weight / 10.0)  # Normalize weight to confidence
        )

    async def _update_weights(self, available_agents: List[str], agent_metrics: Dict[str, AgentLoadMetrics]) -> None:
        """Update agent weights based on current metrics."""
        new_weights = {}

        for agent_id in available_agents:
            metrics = agent_metrics.get(agent_id)
            if not metrics:
                new_weights[agent_id] = 1
                continue

            if self.weight_calculation_method == "health_based":
                # Weight based on health score (1-10)
                weight = max(1, int(metrics.health_score * 10))
            elif self.weight_calculation_method == "inverse_load":
                # Weight inversely proportional to current load
                weight = max(1, int((1.0 - metrics.current_load) * 10))
            elif self.weight_calculation_method == "response_time":
                # Weight inversely proportional to response time
                max_response_time = 5000  # 5 seconds baseline
                normalized_response_time = min(1.0, metrics.average_response_time / max_response_time)
                weight = max(1, int((1.0 - normalized_response_time) * 10))
            elif self.weight_calculation_method == "composite":
                # Composite weight considering multiple factors
                health_factor = metrics.health_score * 0.4
                load_factor = (1.0 - metrics.current_load) * 0.3
                response_factor = max(0, 1.0 - (metrics.average_response_time / 5000)) * 0.3
                composite_score = health_factor + load_factor + response_factor
                weight = max(1, int(composite_score * 10))
            else:
                weight = 1

            new_weights[agent_id] = weight

        # Update weights and rebuild weighted list
        with self._lock:
            self.agent_weights = new_weights
            self._rebuild_weighted_list()

    def _rebuild_weighted_list(self) -> None:
        """Rebuild the weighted list based on current weights."""
        self.weighted_list = []
        for agent_id, weight in self.agent_weights.items():
            self.weighted_list.extend([agent_id] * weight)

        # Reset index when list changes
        self.current_index = 0

    def set_agent_weight(self, agent_id: str, weight: int) -> None:
        """Manually set weight for a specific agent."""
        with self._lock:
            self.agent_weights[agent_id] = max(1, weight)
            self._rebuild_weighted_list()

    def get_agent_weights(self) -> Dict[str, int]:
        """Get current agent weights."""
        with self._lock:
            return self.agent_weights.copy()

    def set_weight_calculation_method(self, method: str) -> None:
        """Change the weight calculation method."""
        valid_methods = ["health_based", "inverse_load", "response_time", "composite"]
        if method in valid_methods:
            self.weight_calculation_method = method
        else:
            raise ValueError(f"Invalid method. Must be one of: {valid_methods}")

    def get_strategy_info(self) -> dict:
        """Get information about this strategy."""
        return {
            'name': 'Weighted Round Robin',
            'description': f'Distributes requests based on agent weights ({self.weight_calculation_method})',
            'best_for': 'Heterogeneous environments with varying agent capabilities',
            'complexity': 'O(1) after weight calculation',
            'fairness': 'Proportional to weights',
            'performance_awareness': 'High',
            'weight_method': self.weight_calculation_method,
            'current_weights': self.get_agent_weights()
        }