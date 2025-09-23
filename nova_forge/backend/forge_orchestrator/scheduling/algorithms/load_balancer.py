"""
Load balancing algorithms for task distribution across agents.

Implements various load balancing strategies to optimize resource utilization
and minimize task completion times across available agents.
"""

from typing import Dict, List, Set, Optional, Tuple, Any, Union
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
from datetime import datetime, timedelta
import logging
from collections import defaultdict, deque
import heapq
import math

from ..models import AgentTask, AgentCapability, ResourceRequirement

logger = logging.getLogger(__name__)


class LoadBalancingStrategy(Enum):
    """Load balancing strategies."""
    ROUND_ROBIN = "round_robin"
    LEAST_CONNECTIONS = "least_connections"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    LEAST_RESPONSE_TIME = "least_response_time"
    RESOURCE_AWARE = "resource_aware"
    CAPABILITY_BASED = "capability_based"
    ADAPTIVE = "adaptive"


@dataclass
class AgentMetrics:
    """Performance metrics for an agent."""
    agent_id: str
    current_load: float  # 0.0 to 1.0
    active_tasks: int
    average_response_time: timedelta
    success_rate: float  # 0.0 to 1.0
    capabilities: List[AgentCapability]
    resource_capacity: Dict[str, int]
    resource_usage: Dict[str, int]
    last_updated: datetime
    health_score: float = field(init=False)

    def __post_init__(self):
        self.health_score = self._calculate_health_score()

    def _calculate_health_score(self) -> float:
        """Calculate overall agent health score."""
        # Factors: low load, high success rate, fast response time
        load_score = 1.0 - self.current_load
        success_score = self.success_rate

        # Response time score (inversely proportional)
        max_response_time = timedelta(minutes=10)
        response_score = max(0, 1.0 - (self.average_response_time.total_seconds() / max_response_time.total_seconds()))

        # Resource utilization score
        total_capacity = sum(self.resource_capacity.values())
        total_usage = sum(self.resource_usage.values())
        resource_score = 1.0 - (total_usage / total_capacity) if total_capacity > 0 else 0.0

        # Weighted average
        return (load_score * 0.3 + success_score * 0.3 + response_score * 0.2 + resource_score * 0.2)


@dataclass
class LoadBalancingResult:
    """Result of load balancing operation."""
    assignments: Dict[str, str]  # task_id -> agent_id
    agent_loads: Dict[str, float]
    predicted_completion_times: Dict[str, datetime]
    load_variance: float
    efficiency_score: float
    warnings: List[str] = field(default_factory=list)


@dataclass
class TaskAssignment:
    """Represents a task assignment to an agent."""
    task_id: str
    agent_id: str
    estimated_duration: timedelta
    priority_score: float
    resource_requirements: Dict[str, int]
    assigned_at: datetime = field(default_factory=datetime.now)


class LoadBalancer:
    """
    Advanced load balancer for distributing tasks across agents.

    Supports multiple balancing strategies and provides intelligent
    task assignment based on agent capabilities, current load, and
    resource requirements.
    """

    def __init__(self, strategy: LoadBalancingStrategy = LoadBalancingStrategy.ADAPTIVE):
        self.strategy = strategy
        self.agent_metrics: Dict[str, AgentMetrics] = {}
        self.assignment_history: List[TaskAssignment] = []
        self.performance_weights: Dict[str, float] = {
            'response_time': 0.3,
            'success_rate': 0.3,
            'resource_efficiency': 0.2,
            'load_balance': 0.2
        }

    async def assign_tasks(self,
                          tasks: List[AgentTask],
                          available_agents: List[str],
                          agent_metrics: Dict[str, AgentMetrics],
                          constraints: Optional[Dict[str, Any]] = None) -> LoadBalancingResult:
        """
        Assign tasks to agents using the configured load balancing strategy.

        Args:
            tasks: Tasks to be assigned
            available_agents: List of available agent IDs
            agent_metrics: Current metrics for each agent
            constraints: Optional constraints for assignment

        Returns:
            LoadBalancingResult with task assignments and metrics
        """
        try:
            self.agent_metrics = agent_metrics.copy()
            constraints = constraints or {}

            # Pre-process tasks by priority
            sorted_tasks = await self._sort_tasks_by_priority(tasks)

            # Apply load balancing strategy
            if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
                assignments = await self._round_robin_assignment(sorted_tasks, available_agents)
            elif self.strategy == LoadBalancingStrategy.LEAST_CONNECTIONS:
                assignments = await self._least_connections_assignment(sorted_tasks, available_agents)
            elif self.strategy == LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN:
                assignments = await self._weighted_round_robin_assignment(sorted_tasks, available_agents)
            elif self.strategy == LoadBalancingStrategy.LEAST_RESPONSE_TIME:
                assignments = await self._least_response_time_assignment(sorted_tasks, available_agents)
            elif self.strategy == LoadBalancingStrategy.RESOURCE_AWARE:
                assignments = await self._resource_aware_assignment(sorted_tasks, available_agents)
            elif self.strategy == LoadBalancingStrategy.CAPABILITY_BASED:
                assignments = await self._capability_based_assignment(sorted_tasks, available_agents)
            else:  # ADAPTIVE
                assignments = await self._adaptive_assignment(sorted_tasks, available_agents, constraints)

            # Calculate metrics
            result = await self._calculate_result_metrics(assignments, tasks)

            # Store assignment history
            await self._record_assignments(assignments, tasks)

            return result

        except Exception as e:
            logger.error(f"Error in load balancing: {e}")
            raise

    async def _sort_tasks_by_priority(self, tasks: List[AgentTask]) -> List[AgentTask]:
        """Sort tasks by priority, deadline, and dependencies."""
        def priority_key(task: AgentTask) -> Tuple[int, float, int]:
            # Priority level (higher first), deadline urgency, dependency count
            deadline_urgency = 0.0
            if hasattr(task, 'deadline') and task.deadline:
                time_to_deadline = (task.deadline - datetime.now()).total_seconds()
                deadline_urgency = 1.0 / max(time_to_deadline, 1.0)

            dependency_count = len(getattr(task, 'dependencies', []))

            return (-task.priority.value, -deadline_urgency, -dependency_count)

        return sorted(tasks, key=priority_key)

    async def _round_robin_assignment(self, tasks: List[AgentTask], agents: List[str]) -> Dict[str, str]:
        """Simple round-robin assignment."""
        assignments = {}
        agent_index = 0

        for task in tasks:
            assignments[task.id] = agents[agent_index]
            agent_index = (agent_index + 1) % len(agents)

        return assignments

    async def _least_connections_assignment(self, tasks: List[AgentTask], agents: List[str]) -> Dict[str, str]:
        """Assign tasks to agents with least active connections."""
        assignments = {}
        agent_loads = {agent_id: self.agent_metrics[agent_id].active_tasks for agent_id in agents}

        for task in tasks:
            # Find agent with minimum active tasks
            min_agent = min(agent_loads.keys(), key=lambda x: agent_loads[x])
            assignments[task.id] = min_agent
            agent_loads[min_agent] += 1

        return assignments

    async def _weighted_round_robin_assignment(self, tasks: List[AgentTask], agents: List[str]) -> Dict[str, str]:
        """Weighted round-robin based on agent capabilities."""
        assignments = {}

        # Calculate weights based on agent health scores
        weights = {}
        for agent_id in agents:
            if agent_id in self.agent_metrics:
                weights[agent_id] = max(1, int(self.agent_metrics[agent_id].health_score * 10))
            else:
                weights[agent_id] = 1

        # Create weighted agent list
        weighted_agents = []
        for agent_id, weight in weights.items():
            weighted_agents.extend([agent_id] * weight)

        # Round-robin through weighted list
        agent_index = 0
        for task in tasks:
            assignments[task.id] = weighted_agents[agent_index]
            agent_index = (agent_index + 1) % len(weighted_agents)

        return assignments

    async def _least_response_time_assignment(self, tasks: List[AgentTask], agents: List[str]) -> Dict[str, str]:
        """Assign to agents with best response times."""
        assignments = {}

        for task in tasks:
            best_agent = min(
                agents,
                key=lambda agent_id: self.agent_metrics.get(agent_id, AgentMetrics(
                    agent_id=agent_id,
                    current_load=1.0,
                    active_tasks=999,
                    average_response_time=timedelta(hours=1),
                    success_rate=0.5,
                    capabilities=[],
                    resource_capacity={},
                    resource_usage={},
                    last_updated=datetime.now()
                )).average_response_time.total_seconds()
            )
            assignments[task.id] = best_agent

        return assignments

    async def _resource_aware_assignment(self, tasks: List[AgentTask], agents: List[str]) -> Dict[str, str]:
        """Assign based on resource availability and requirements."""
        assignments = {}

        # Track current resource usage
        current_usage = {}
        for agent_id in agents:
            if agent_id in self.agent_metrics:
                current_usage[agent_id] = self.agent_metrics[agent_id].resource_usage.copy()
            else:
                current_usage[agent_id] = {}

        for task in tasks:
            best_agent = None
            best_score = float('-inf')

            task_resources = getattr(task, 'resource_requirements', {})

            for agent_id in agents:
                if agent_id not in self.agent_metrics:
                    continue

                agent = self.agent_metrics[agent_id]
                score = await self._calculate_resource_fitness(agent, task_resources, current_usage[agent_id])

                if score > best_score:
                    best_score = score
                    best_agent = agent_id

            if best_agent:
                assignments[task.id] = best_agent
                # Update resource usage
                for resource, amount in task_resources.items():
                    current_usage[best_agent][resource] = current_usage[best_agent].get(resource, 0) + amount

        return assignments

    async def _capability_based_assignment(self, tasks: List[AgentTask], agents: List[str]) -> Dict[str, str]:
        """Assign based on agent capabilities and task requirements."""
        assignments = {}

        for task in tasks:
            required_capabilities = getattr(task, 'required_capabilities', [])

            # Score agents by capability match
            agent_scores = {}
            for agent_id in agents:
                if agent_id not in self.agent_metrics:
                    agent_scores[agent_id] = 0.0
                    continue

                agent = self.agent_metrics[agent_id]
                score = await self._calculate_capability_match(agent.capabilities, required_capabilities)

                # Adjust score by current load
                load_penalty = agent.current_load * 0.5
                agent_scores[agent_id] = score - load_penalty

            # Assign to best matching agent
            if agent_scores:
                best_agent = max(agent_scores.keys(), key=lambda x: agent_scores[x])
                assignments[task.id] = best_agent

        return assignments

    async def _adaptive_assignment(self, tasks: List[AgentTask], agents: List[str], constraints: Dict[str, Any]) -> Dict[str, str]:
        """Adaptive assignment combining multiple strategies."""
        assignments = {}

        # Analyze current system state
        system_load = await self._calculate_system_load(agents)
        resource_pressure = await self._calculate_resource_pressure(agents)

        for task in tasks:
            # Choose strategy based on current conditions
            if resource_pressure > 0.8:
                # High resource pressure - prioritize resource efficiency
                best_agent = await self._find_best_resource_agent(task, agents)
            elif system_load > 0.7:
                # High system load - balance load
                best_agent = await self._find_least_loaded_agent(agents)
            else:
                # Normal conditions - optimize for capability match
                best_agent = await self._find_best_capability_agent(task, agents)

            if best_agent:
                assignments[task.id] = best_agent

        return assignments

    async def _calculate_resource_fitness(self, agent: AgentMetrics, task_resources: Dict[str, int], current_usage: Dict[str, int]) -> float:
        """Calculate how well an agent fits resource requirements."""
        if not task_resources:
            return agent.health_score

        total_score = 0.0
        resource_count = 0

        for resource, required in task_resources.items():
            capacity = agent.resource_capacity.get(resource, 0)
            used = current_usage.get(resource, 0)
            available = capacity - used

            if available >= required:
                # Calculate efficiency score
                utilization = (used + required) / capacity if capacity > 0 else 0
                efficiency = 1.0 - abs(0.7 - utilization)  # Optimal at 70% utilization
                total_score += efficiency
            else:
                # Not enough resources
                total_score -= 1.0

            resource_count += 1

        if resource_count == 0:
            return agent.health_score

        resource_score = total_score / resource_count
        return (resource_score * 0.7) + (agent.health_score * 0.3)

    async def _calculate_capability_match(self, agent_capabilities: List[AgentCapability], required_capabilities: List[str]) -> float:
        """Calculate capability match score."""
        if not required_capabilities:
            return 1.0

        agent_caps = {cap.name for cap in agent_capabilities}
        required_caps = set(required_capabilities)

        if not required_caps:
            return 1.0

        matched = len(agent_caps.intersection(required_caps))
        total_required = len(required_caps)

        return matched / total_required

    async def _calculate_system_load(self, agents: List[str]) -> float:
        """Calculate overall system load."""
        if not agents:
            return 0.0

        total_load = sum(
            self.agent_metrics.get(agent_id, AgentMetrics(
                agent_id=agent_id,
                current_load=0.5,
                active_tasks=0,
                average_response_time=timedelta(seconds=1),
                success_rate=1.0,
                capabilities=[],
                resource_capacity={},
                resource_usage={},
                last_updated=datetime.now()
            )).current_load
            for agent_id in agents
        )

        return total_load / len(agents)

    async def _calculate_resource_pressure(self, agents: List[str]) -> float:
        """Calculate system-wide resource pressure."""
        total_pressure = 0.0
        agent_count = 0

        for agent_id in agents:
            if agent_id not in self.agent_metrics:
                continue

            agent = self.agent_metrics[agent_id]

            for resource in agent.resource_capacity:
                capacity = agent.resource_capacity[resource]
                usage = agent.resource_usage.get(resource, 0)

                if capacity > 0:
                    pressure = usage / capacity
                    total_pressure += pressure

            agent_count += 1

        return total_pressure / max(agent_count, 1)

    async def _find_best_resource_agent(self, task: AgentTask, agents: List[str]) -> Optional[str]:
        """Find agent with best resource fit for task."""
        task_resources = getattr(task, 'resource_requirements', {})
        best_agent = None
        best_score = float('-inf')

        for agent_id in agents:
            if agent_id not in self.agent_metrics:
                continue

            agent = self.agent_metrics[agent_id]
            score = await self._calculate_resource_fitness(agent, task_resources, agent.resource_usage)

            if score > best_score:
                best_score = score
                best_agent = agent_id

        return best_agent

    async def _find_least_loaded_agent(self, agents: List[str]) -> Optional[str]:
        """Find agent with lowest current load."""
        return min(
            agents,
            key=lambda agent_id: self.agent_metrics.get(agent_id, AgentMetrics(
                agent_id=agent_id,
                current_load=1.0,
                active_tasks=999,
                average_response_time=timedelta(hours=1),
                success_rate=0.5,
                capabilities=[],
                resource_capacity={},
                resource_usage={},
                last_updated=datetime.now()
            )).current_load
        ) if agents else None

    async def _find_best_capability_agent(self, task: AgentTask, agents: List[str]) -> Optional[str]:
        """Find agent with best capability match for task."""
        required_capabilities = getattr(task, 'required_capabilities', [])
        best_agent = None
        best_score = float('-inf')

        for agent_id in agents:
            if agent_id not in self.agent_metrics:
                continue

            agent = self.agent_metrics[agent_id]

            capability_score = await self._calculate_capability_match(agent.capabilities, required_capabilities)
            combined_score = (capability_score * 0.7) + (agent.health_score * 0.3)

            if combined_score > best_score:
                best_score = combined_score
                best_agent = agent_id

        return best_agent

    async def _calculate_result_metrics(self, assignments: Dict[str, str], tasks: List[AgentTask]) -> LoadBalancingResult:
        """Calculate metrics for the load balancing result."""
        # Calculate agent loads after assignment
        agent_loads = {}
        for agent_id in self.agent_metrics:
            base_load = self.agent_metrics[agent_id].current_load
            additional_tasks = sum(1 for task_id, assigned_agent in assignments.items() if assigned_agent == agent_id)
            agent_loads[agent_id] = min(1.0, base_load + (additional_tasks * 0.1))

        # Calculate load variance
        if agent_loads:
            mean_load = sum(agent_loads.values()) / len(agent_loads)
            variance = sum((load - mean_load) ** 2 for load in agent_loads.values()) / len(agent_loads)
            load_variance = math.sqrt(variance)
        else:
            load_variance = 0.0

        # Predict completion times (simplified)
        predicted_times = {}
        for task_id, agent_id in assignments.items():
            if agent_id in self.agent_metrics:
                base_time = self.agent_metrics[agent_id].average_response_time
                load_multiplier = 1.0 + agent_loads.get(agent_id, 0.5)
                predicted_time = datetime.now() + timedelta(seconds=base_time.total_seconds() * load_multiplier)
                predicted_times[task_id] = predicted_time

        # Calculate efficiency score
        efficiency_score = max(0.0, 1.0 - load_variance)

        # Generate warnings
        warnings = []
        if load_variance > 0.3:
            warnings.append("High load variance detected - consider rebalancing")

        overloaded_agents = [agent_id for agent_id, load in agent_loads.items() if load > 0.9]
        if overloaded_agents:
            warnings.append(f"Agents near capacity: {', '.join(overloaded_agents)}")

        return LoadBalancingResult(
            assignments=assignments,
            agent_loads=agent_loads,
            predicted_completion_times=predicted_times,
            load_variance=load_variance,
            efficiency_score=efficiency_score,
            warnings=warnings
        )

    async def _record_assignments(self, assignments: Dict[str, str], tasks: List[AgentTask]) -> None:
        """Record assignment history for learning and optimization."""
        for task in tasks:
            if task.id in assignments:
                assignment = TaskAssignment(
                    task_id=task.id,
                    agent_id=assignments[task.id],
                    estimated_duration=timedelta(hours=1),  # Default estimate
                    priority_score=float(task.priority.value),
                    resource_requirements=getattr(task, 'resource_requirements', {})
                )
                self.assignment_history.append(assignment)

        # Keep only recent history (last 1000 assignments)
        if len(self.assignment_history) > 1000:
            self.assignment_history = self.assignment_history[-1000:]

    def get_performance_insights(self) -> Dict[str, Any]:
        """Generate performance insights from assignment history."""
        if not self.assignment_history:
            return {"message": "No assignment history available"}

        # Agent performance analysis
        agent_stats = defaultdict(lambda: {"assignments": 0, "avg_priority": 0.0})

        for assignment in self.assignment_history:
            agent_id = assignment.agent_id
            agent_stats[agent_id]["assignments"] += 1
            agent_stats[agent_id]["avg_priority"] += assignment.priority_score

        # Calculate averages
        for agent_id, stats in agent_stats.items():
            if stats["assignments"] > 0:
                stats["avg_priority"] /= stats["assignments"]

        # Strategy effectiveness
        recent_assignments = self.assignment_history[-100:] if len(self.assignment_history) >= 100 else self.assignment_history

        return {
            "total_assignments": len(self.assignment_history),
            "agent_statistics": dict(agent_stats),
            "recent_activity": len(recent_assignments),
            "strategy": self.strategy.value,
            "recommendations": self._generate_recommendations(agent_stats)
        }

    def _generate_recommendations(self, agent_stats: Dict[str, Dict[str, Any]]) -> List[str]:
        """Generate optimization recommendations."""
        recommendations = []

        if not agent_stats:
            return ["No data available for recommendations"]

        # Check for load imbalance
        assignments = [stats["assignments"] for stats in agent_stats.values()]
        if assignments:
            max_assignments = max(assignments)
            min_assignments = min(assignments)

            if max_assignments > min_assignments * 2:
                recommendations.append("Significant load imbalance detected - consider adjusting weights")

        # Check for underutilized agents
        underutilized = [agent_id for agent_id, stats in agent_stats.items() if stats["assignments"] < 5]
        if underutilized:
            recommendations.append(f"Underutilized agents: {', '.join(underutilized)}")

        return recommendations if recommendations else ["System appears well-balanced"]