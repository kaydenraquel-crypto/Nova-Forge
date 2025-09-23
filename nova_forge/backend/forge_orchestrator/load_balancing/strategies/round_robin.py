"""
Round-robin load balancing strategy implementation.

Simple round-robin distribution ensuring even task distribution across
all available agents regardless of their current load or performance.
"""

from typing import List, Optional
import threading
from datetime import datetime

from ..load_balancer import AgentLoadMetrics, LoadBalancingDecision, LoadBalancingStrategy


class RoundRobinStrategy:
    """
    Simple round-robin load balancing strategy.

    Distributes requests evenly across all available agents in a circular fashion.
    Best for scenarios where all agents have similar capabilities and performance.
    """

    def __init__(self):
        self.current_index = 0
        self._lock = threading.Lock()

    async def select_agent(self,
                          available_agents: List[str],
                          agent_metrics: dict[str, AgentLoadMetrics],
                          **kwargs) -> Optional[LoadBalancingDecision]:
        """
        Select agent using round-robin algorithm.

        Args:
            available_agents: List of available agent IDs
            agent_metrics: Current metrics for all agents
            **kwargs: Additional parameters (ignored for round-robin)

        Returns:
            LoadBalancingDecision with selected agent
        """
        if not available_agents:
            return None

        with self._lock:
            selected_agent = available_agents[self.current_index % len(available_agents)]
            self.current_index += 1

        # Get agent metrics for decision
        metrics = agent_metrics.get(selected_agent)

        return LoadBalancingDecision(
            selected_agent=selected_agent,
            strategy_used=LoadBalancingStrategy.ROUND_ROBIN,
            decision_time=datetime.now(),
            selection_reason="Round-robin selection",
            agent_load_before=metrics.current_load if metrics else 0.0,
            agent_load_after=(metrics.current_load + 0.1) if metrics else 0.1,
            confidence_score=1.0 / len(available_agents)  # Confidence decreases with more agents
        )

    def reset_index(self) -> None:
        """Reset the round-robin index to 0."""
        with self._lock:
            self.current_index = 0

    def get_current_index(self) -> int:
        """Get the current round-robin index."""
        with self._lock:
            return self.current_index

    def get_strategy_info(self) -> dict:
        """Get information about this strategy."""
        return {
            'name': 'Round Robin',
            'description': 'Distributes requests evenly across all available agents',
            'best_for': 'Homogeneous agent environments with similar performance',
            'complexity': 'O(1)',
            'fairness': 'Perfect',
            'performance_awareness': 'None'
        }