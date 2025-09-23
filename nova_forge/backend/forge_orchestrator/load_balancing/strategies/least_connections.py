"""
Least connections load balancing strategy implementation.

Directs requests to the agent with the fewest active connections,
providing good load distribution for varying request durations.
"""

from typing import List, Optional, Dict
from datetime import datetime

from ..load_balancer import AgentLoadMetrics, LoadBalancingDecision, LoadBalancingStrategy


class LeastConnectionsStrategy:
    """
    Least connections load balancing strategy.

    Routes requests to the agent with the fewest active connections.
    Ideal for scenarios where request processing times vary significantly.
    """

    def __init__(self, consider_agent_capacity: bool = True):
        self.consider_agent_capacity = consider_agent_capacity

    async def select_agent(self,
                          available_agents: List[str],
                          agent_metrics: Dict[str, AgentLoadMetrics],
                          **kwargs) -> Optional[LoadBalancingDecision]:
        """
        Select agent with the least connections.

        Args:
            available_agents: List of available agent IDs
            agent_metrics: Current metrics for all agents
            **kwargs: Additional parameters

        Returns:
            LoadBalancingDecision with selected agent
        """
        if not available_agents:
            return None

        best_agent = None
        best_score = float('inf')
        selection_reason = ""

        for agent_id in available_agents:
            metrics = agent_metrics.get(agent_id)
            if not metrics:
                continue

            if self.consider_agent_capacity:
                # Calculate effective load considering agent capacity
                # Agents with higher health scores can handle more connections
                capacity_factor = max(0.1, metrics.health_score)
                effective_connections = metrics.active_connections / capacity_factor
                score = effective_connections
                reason_suffix = f" (capacity-adjusted: {effective_connections:.1f})"
            else:
                # Simple connection count
                score = metrics.active_connections
                reason_suffix = ""

            if score < best_score:
                best_score = score
                best_agent = agent_id
                selection_reason = f"Least connections: {metrics.active_connections}{reason_suffix}"

        if not best_agent:
            return None

        metrics = agent_metrics[best_agent]

        # Calculate confidence based on connection distribution
        all_connections = [
            agent_metrics[aid].active_connections
            for aid in available_agents
            if aid in agent_metrics
        ]

        if all_connections:
            max_connections = max(all_connections)
            if max_connections > 0:
                confidence = 1.0 - (metrics.active_connections / max_connections)
            else:
                confidence = 1.0
        else:
            confidence = 0.5

        return LoadBalancingDecision(
            selected_agent=best_agent,
            strategy_used=LoadBalancingStrategy.LEAST_CONNECTIONS,
            decision_time=datetime.now(),
            selection_reason=selection_reason,
            agent_load_before=metrics.current_load,
            agent_load_after=metrics.current_load + 0.1,
            confidence_score=confidence
        )

    def get_connection_distribution(self, agent_metrics: Dict[str, AgentLoadMetrics]) -> Dict[str, int]:
        """Get current connection distribution across agents."""
        return {
            agent_id: metrics.active_connections
            for agent_id, metrics in agent_metrics.items()
        }

    def analyze_load_balance(self, agent_metrics: Dict[str, AgentLoadMetrics]) -> Dict[str, float]:
        """Analyze how well balanced the current load is."""
        connections = [metrics.active_connections for metrics in agent_metrics.values()]

        if not connections:
            return {'balance_score': 0.0, 'variance': 0.0, 'coefficient_of_variation': 0.0}

        mean_connections = sum(connections) / len(connections)
        variance = sum((c - mean_connections) ** 2 for c in connections) / len(connections)
        std_deviation = variance ** 0.5

        # Calculate coefficient of variation (lower is better)
        cv = std_deviation / mean_connections if mean_connections > 0 else 0

        # Balance score (1.0 is perfect balance, 0.0 is completely unbalanced)
        balance_score = max(0.0, 1.0 - cv)

        return {
            'balance_score': balance_score,
            'variance': variance,
            'coefficient_of_variation': cv,
            'mean_connections': mean_connections,
            'std_deviation': std_deviation,
            'total_connections': sum(connections),
            'agent_count': len(connections)
        }

    def get_strategy_info(self) -> dict:
        """Get information about this strategy."""
        return {
            'name': 'Least Connections',
            'description': 'Routes to agent with fewest active connections',
            'best_for': 'Variable request processing times',
            'complexity': 'O(n) where n is number of agents',
            'fairness': 'High for connection distribution',
            'performance_awareness': 'Medium' if self.consider_agent_capacity else 'Low',
            'considers_capacity': self.consider_agent_capacity
        }