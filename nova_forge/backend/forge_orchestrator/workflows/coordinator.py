"""
Agent Coordinator for Nova Forge Workflow Engine

Manages agent assignment, load balancing, capability matching, and task delegation
across the multi-agent ecosystem.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict

from ..db.connection_pool import DatabasePool
from ..telemetry.tracing import trace_agent_coordination
from .workflow_models import AgentTask, AgentInfo, WorkflowState, TaskResult


logger = logging.getLogger(__name__)


class AgentStatus(Enum):
    """Agent availability status"""
    AVAILABLE = "available"
    BUSY = "busy"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"
    ERROR = "error"


class TaskPriority(Enum):
    """Task execution priority levels"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class AgentCapability:
    """Agent capability definition"""
    name: str
    category: str
    confidence_score: float = 1.0
    resource_requirements: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentState:
    """Current state of an agent"""
    agent_id: str
    status: AgentStatus
    current_task_id: Optional[str] = None
    capabilities: List[AgentCapability] = field(default_factory=list)
    load_score: float = 0.0
    last_heartbeat: datetime = field(default_factory=datetime.utcnow)
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    error_count: int = 0
    total_tasks_completed: int = 0


@dataclass
class TaskAssignment:
    """Task assignment to agent"""
    task_id: str
    agent_id: str
    assigned_at: datetime
    priority: TaskPriority
    estimated_duration: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class AgentCoordinator:
    """
    Coordinates agent assignments and manages the agent ecosystem.

    Features:
    - Intelligent agent selection based on capabilities
    - Load balancing and resource optimization
    - Health monitoring and failover
    - Performance tracking and optimization
    """

    def __init__(self, db_pool: DatabasePool):
        self.db_pool = db_pool

        # Agent registry and state tracking
        self._agents: Dict[str, AgentState] = {}
        self._agent_locks: Dict[str, asyncio.Lock] = {}
        self._task_assignments: Dict[str, TaskAssignment] = {}
        self._capability_index: Dict[str, Set[str]] = defaultdict(set)

        # Coordination configuration
        self._heartbeat_timeout = timedelta(minutes=5)
        self._max_agent_load = 5
        self._assignment_timeout = timedelta(minutes=30)

        # Performance tracking
        self._assignment_history: List[TaskAssignment] = []
        self._performance_cache: Dict[str, Dict[str, float]] = {}

        logger.info("AgentCoordinator initialized")

    async def initialize(self) -> None:
        """Initialize coordinator components"""
        try:
            # Load existing agent registrations from database
            await self._load_agent_registry()

            # Start background monitoring tasks
            asyncio.create_task(self._monitor_agent_health())
            asyncio.create_task(self._cleanup_stale_assignments())

            logger.info("AgentCoordinator initialization complete")

        except Exception as e:
            logger.error(f"Failed to initialize AgentCoordinator: {e}")
            raise

    async def register_agent(
        self,
        agent_info: AgentInfo,
        capabilities: List[AgentCapability]
    ) -> bool:
        """Register a new agent with capabilities"""
        try:
            agent_state = AgentState(
                agent_id=agent_info.id,
                status=AgentStatus.AVAILABLE,
                capabilities=capabilities,
                last_heartbeat=datetime.now(datetime.timezone.utc)
            )

            self._agents[agent_info.id] = agent_state
            self._agent_locks[agent_info.id] = asyncio.Lock()

            # Update capability index
            for capability in capabilities:
                self._capability_index[capability.name].add(agent_info.id)

            # Persist to database
            await self._save_agent_registration(agent_info, capabilities)

            logger.info(f"Registered agent {agent_info.id} with {len(capabilities)} capabilities")
            return True

        except Exception as e:
            logger.error(f"Failed to register agent {agent_info.id}: {e}")
            return False

    async def unregister_agent(self, agent_id: str) -> bool:
        """Unregister an agent"""
        try:
            if agent_id not in self._agents:
                return False

            agent_state = self._agents[agent_id]

            # Cancel any active tasks
            if agent_state.current_task_id:
                await self._cancel_agent_task(agent_id, agent_state.current_task_id)

            # Remove from capability index
            for capability in agent_state.capabilities:
                self._capability_index[capability.name].discard(agent_id)

            # Cleanup
            del self._agents[agent_id]
            del self._agent_locks[agent_id]

            # Remove from database
            await self._remove_agent_registration(agent_id)

            logger.info(f"Unregistered agent {agent_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to unregister agent {agent_id}: {e}")
            return False

    @trace_agent_coordination
    async def assign_agent(
        self,
        task: AgentTask,
        priority: TaskPriority = TaskPriority.NORMAL
    ) -> Optional[str]:
        """Assign an optimal agent for a task"""
        try:
            # Find candidate agents
            candidates = await self._find_candidate_agents(task)

            if not candidates:
                logger.warning(f"No available agents found for task {task.id}")
                return None

            # Score and rank candidates
            scored_candidates = await self._score_candidates(task, candidates)

            if not scored_candidates:
                logger.warning(f"No suitable agents found for task {task.id}")
                return None

            # Select best agent
            best_agent_id = scored_candidates[0][0]
            agent_state = self._agents[best_agent_id]

            # Create assignment
            assignment = TaskAssignment(
                task_id=task.id,
                agent_id=best_agent_id,
                assigned_at=datetime.now(datetime.timezone.utc),
                priority=priority,
                estimated_duration=task.estimated_duration_minutes
            )

            # Lock agent and update state
            async with self._agent_locks[best_agent_id]:
                agent_state.status = AgentStatus.BUSY
                agent_state.current_task_id = task.id
                agent_state.load_score += self._calculate_task_load(task)

            self._task_assignments[task.id] = assignment
            self._assignment_history.append(assignment)

            logger.info(f"Assigned task {task.id} to agent {best_agent_id}")
            return best_agent_id

        except Exception as e:
            logger.error(f"Failed to assign agent for task {task.id}: {e}")
            return None

    async def execute_task(
        self,
        agent_id: str,
        task: AgentTask,
        workflow_state: WorkflowState
    ) -> TaskResult:
        """Execute a task through the assigned agent"""
        try:
            agent_state = self._agents.get(agent_id)
            if not agent_state:
                raise ValueError(f"Agent {agent_id} not found")

            # Prepare execution context
            execution_context = {
                "task": task,
                "workflow_state": workflow_state,
                "agent_capabilities": agent_state.capabilities,
                "execution_id": workflow_state.execution_id
            }

            # Execute through agent connector
            result = await self._execute_through_connector(agent_id, execution_context)

            # Update agent performance metrics
            await self._update_agent_performance(agent_id, task, result)

            return result

        except Exception as e:
            logger.error(f"Failed to execute task {task.id} on agent {agent_id}: {e}")
            # Update error count
            if agent_id in self._agents:
                self._agents[agent_id].error_count += 1
            raise

        finally:
            # Release agent
            await self._release_agent(agent_id, task.id)

    async def get_available_agents(self) -> List[AgentInfo]:
        """Get list of available agents"""
        available_agents = []

        for agent_id, agent_state in self._agents.items():
            if agent_state.status == AgentStatus.AVAILABLE:
                # Convert to AgentInfo (simplified)
                agent_info = AgentInfo(
                    id=agent_id,
                    name=agent_id,
                    capabilities=[cap.name for cap in agent_state.capabilities],
                    status=agent_state.status.value
                )
                available_agents.append(agent_info)

        return available_agents

    async def get_agent_status(self, agent_id: str) -> Optional[AgentStatus]:
        """Get current status of an agent"""
        agent_state = self._agents.get(agent_id)
        return agent_state.status if agent_state else None

    async def update_agent_heartbeat(self, agent_id: str) -> bool:
        """Update agent heartbeat"""
        if agent_id in self._agents:
            self._agents[agent_id].last_heartbeat = datetime.now(datetime.timezone.utc)
            return True
        return False

    async def _find_candidate_agents(self, task: AgentTask) -> List[str]:
        """Find agents capable of executing the task"""
        candidates = set()

        # Find agents with required capabilities
        for required_capability in task.required_capabilities:
            if required_capability in self._capability_index:
                candidates.update(self._capability_index[required_capability])

        # Filter by availability and status
        available_candidates = []
        for agent_id in candidates:
            agent_state = self._agents.get(agent_id)
            if (agent_state and
                agent_state.status == AgentStatus.AVAILABLE and
                agent_state.load_score < self._max_agent_load):
                available_candidates.append(agent_id)

        return available_candidates

    async def _score_candidates(
        self,
        task: AgentTask,
        candidates: List[str]
    ) -> List[Tuple[str, float]]:
        """Score and rank candidate agents"""
        scored_candidates = []

        for agent_id in candidates:
            agent_state = self._agents[agent_id]
            score = await self._calculate_agent_score(task, agent_state)
            scored_candidates.append((agent_id, score))

        # Sort by score (higher is better)
        scored_candidates.sort(key=lambda x: x[1], reverse=True)
        return scored_candidates

    async def _calculate_agent_score(self, task: AgentTask, agent_state: AgentState) -> float:
        """Calculate suitability score for agent-task pairing"""
        score = 0.0

        # Capability match score
        capability_score = self._calculate_capability_score(task, agent_state.capabilities)
        score += capability_score * 0.4

        # Load balance score (lower load = higher score)
        load_score = max(0, (self._max_agent_load - agent_state.load_score) / self._max_agent_load)
        score += load_score * 0.3

        # Performance history score
        performance_score = self._get_agent_performance_score(agent_state.agent_id, task.task_type)
        score += performance_score * 0.2

        # Reliability score (lower error rate = higher score)
        reliability_score = max(0, 1.0 - (agent_state.error_count / max(agent_state.total_tasks_completed, 1)))
        score += reliability_score * 0.1

        return score

    def _calculate_capability_score(
        self,
        task: AgentTask,
        agent_capabilities: List[AgentCapability]
    ) -> float:
        """Calculate how well agent capabilities match task requirements"""
        if not task.required_capabilities:
            return 1.0

        agent_cap_names = {cap.name for cap in agent_capabilities}
        required_caps = set(task.required_capabilities)

        # Calculate coverage
        covered_caps = agent_cap_names.intersection(required_caps)
        coverage_ratio = len(covered_caps) / len(required_caps)

        # Calculate confidence score
        confidence_scores = []
        for cap in agent_capabilities:
            if cap.name in required_caps:
                confidence_scores.append(cap.confidence_score)

        avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0

        return coverage_ratio * avg_confidence

    def _get_agent_performance_score(self, agent_id: str, task_type: str) -> float:
        """Get historical performance score for agent on task type"""
        if agent_id not in self._performance_cache:
            return 0.5  # Default neutral score

        agent_perf = self._performance_cache[agent_id]
        return agent_perf.get(task_type, 0.5)

    def _calculate_task_load(self, task: AgentTask) -> float:
        """Calculate load score for a task"""
        base_load = 1.0

        # Adjust based on estimated duration
        if task.estimated_duration_minutes:
            duration_factor = min(task.estimated_duration_minutes / 60.0, 3.0)  # Cap at 3 hours
            base_load *= duration_factor

        # Adjust based on complexity
        complexity_factor = len(task.required_capabilities) * 0.1
        base_load += complexity_factor

        return base_load

    async def _execute_through_connector(
        self,
        agent_id: str,
        execution_context: Dict[str, Any]
    ) -> TaskResult:
        """Execute task through agent connector (placeholder)"""
        # This would integrate with the actual agent connectors
        # For now, return a mock result
        task = execution_context["task"]

        # Simulate execution time
        await asyncio.sleep(0.1)

        return TaskResult(
            task_id=task.id,
            agent_id=agent_id,
            success=True,
            result_data={"status": "completed", "output": "Task executed successfully"},
            execution_time_seconds=0.1,
            artifacts=[]
        )

    async def _update_agent_performance(
        self,
        agent_id: str,
        task: AgentTask,
        result: TaskResult
    ) -> None:
        """Update agent performance metrics"""
        try:
            agent_state = self._agents[agent_id]
            agent_state.total_tasks_completed += 1

            # Update performance cache
            if agent_id not in self._performance_cache:
                self._performance_cache[agent_id] = {}

            task_type = task.task_type
            current_score = self._performance_cache[agent_id].get(task_type, 0.5)

            # Calculate new score based on result
            task_score = 1.0 if result.success else 0.0

            # Exponential moving average
            alpha = 0.1
            new_score = alpha * task_score + (1 - alpha) * current_score
            self._performance_cache[agent_id][task_type] = new_score

        except Exception as e:
            logger.warning(f"Failed to update performance metrics for agent {agent_id}: {e}")

    async def _release_agent(self, agent_id: str, task_id: str) -> None:
        """Release agent from task assignment"""
        try:
            async with self._agent_locks.get(agent_id, asyncio.Lock()):
                agent_state = self._agents.get(agent_id)
                if agent_state and agent_state.current_task_id == task_id:
                    agent_state.status = AgentStatus.AVAILABLE
                    agent_state.current_task_id = None
                    agent_state.load_score = max(0, agent_state.load_score - 1.0)

            # Remove task assignment
            if task_id in self._task_assignments:
                del self._task_assignments[task_id]

        except Exception as e:
            logger.error(f"Failed to release agent {agent_id} from task {task_id}: {e}")

    async def _monitor_agent_health(self) -> None:
        """Background task to monitor agent health"""
        while True:
            try:
                current_time = datetime.now(datetime.timezone.utc)

                for agent_id, agent_state in list(self._agents.items()):
                    # Check heartbeat timeout
                    time_since_heartbeat = current_time - agent_state.last_heartbeat

                    if time_since_heartbeat > self._heartbeat_timeout:
                        if agent_state.status != AgentStatus.OFFLINE:
                            logger.warning(f"Agent {agent_id} heartbeat timeout, marking as offline")
                            agent_state.status = AgentStatus.OFFLINE

                            # Cancel current task if any
                            if agent_state.current_task_id:
                                await self._cancel_agent_task(agent_id, agent_state.current_task_id)

                await asyncio.sleep(60)  # Check every minute

            except Exception as e:
                logger.error(f"Error in agent health monitoring: {e}")
                await asyncio.sleep(60)

    async def _cleanup_stale_assignments(self) -> None:
        """Background task to cleanup stale task assignments"""
        while True:
            try:
                current_time = datetime.now(datetime.timezone.utc)

                for task_id, assignment in list(self._task_assignments.items()):
                    assignment_age = current_time - assignment.assigned_at

                    if assignment_age > self._assignment_timeout:
                        logger.warning(f"Task assignment {task_id} timeout, releasing agent {assignment.agent_id}")
                        await self._release_agent(assignment.agent_id, task_id)

                await asyncio.sleep(300)  # Check every 5 minutes

            except Exception as e:
                logger.error(f"Error in assignment cleanup: {e}")
                await asyncio.sleep(300)

    async def _cancel_agent_task(self, agent_id: str, task_id: str) -> None:
        """Cancel a task assigned to an agent"""
        try:
            # This would integrate with agent connectors to cancel the task
            logger.info(f"Cancelling task {task_id} on agent {agent_id}")
            await self._release_agent(agent_id, task_id)

        except Exception as e:
            logger.error(f"Failed to cancel task {task_id} on agent {agent_id}: {e}")

    async def _load_agent_registry(self) -> None:
        """Load existing agent registrations from database"""
        try:
            async with self.db_pool.get_connection() as conn:
                # Load agent registrations from database
                query = """
                    SELECT agent_id, agent_data, capabilities_data, status, last_heartbeat
                    FROM agent_registry
                    WHERE status != 'deleted'
                """

                result = await conn.execute(text(query))
                rows = await result.fetchall()

                for row in rows:
                    try:
                        agent_data = json.loads(row.agent_data)
                        capabilities_data = json.loads(row.capabilities_data)

                        # Reconstruct agent info
                        agent_info = AgentInfo(
                            id=row.agent_id,
                            name=agent_data.get('name', row.agent_id),
                            agent_type=AgentType(agent_data.get('agent_type', 'custom')),
                            capabilities=agent_data.get('capabilities', [])
                        )

                        # Reconstruct capabilities
                        capabilities = [
                            AgentCapability(
                                name=cap['name'],
                                category=cap['category'],
                                confidence_score=cap.get('confidence_score', 1.0)
                            )
                            for cap in capabilities_data
                        ]

                        # Create agent state
                        agent_state = AgentState(
                            agent_id=row.agent_id,
                            status=AgentStatus(row.status),
                            capabilities=capabilities,
                            last_heartbeat=row.last_heartbeat
                        )

                        # Register in memory
                        self._agents[row.agent_id] = agent_state
                        self._agent_locks[row.agent_id] = asyncio.Lock()

                        # Update capability index
                        for capability in capabilities:
                            self._capability_index[capability.name].add(row.agent_id)

                        logger.debug(f"Loaded agent {row.agent_id} from database")

                    except Exception as agent_error:
                        logger.warning(f"Failed to load agent {row.agent_id}: {agent_error}")

                logger.info(f"Loaded {len(self._agents)} agents from database")

        except Exception as e:
            logger.error(f"Failed to load agent registry: {e}")

    async def _save_agent_registration(
        self,
        agent_info: AgentInfo,
        capabilities: List[AgentCapability]
    ) -> None:
        """Save agent registration to database"""
        try:
            async with self.db_pool.get_connection() as conn:
                # Prepare data for storage
                agent_data = {
                    'name': agent_info.name,
                    'agent_type': agent_info.agent_type.value,
                    'capabilities': agent_info.capabilities,
                    'endpoint': agent_info.endpoint,
                    'version': agent_info.version,
                    'metadata': agent_info.metadata
                }

                capabilities_data = [
                    {
                        'name': cap.name,
                        'category': cap.category,
                        'confidence_score': cap.confidence_score,
                        'resource_requirements': cap.resource_requirements,
                        'metadata': cap.metadata
                    }
                    for cap in capabilities
                ]

                # Insert or update agent registration
                query = """
                    INSERT INTO agent_registry (
                        agent_id, agent_data, capabilities_data, status, last_heartbeat, created_at
                    ) VALUES (
                        :agent_id, :agent_data, :capabilities_data, :status, :last_heartbeat, :created_at
                    )
                    ON CONFLICT (agent_id) DO UPDATE SET
                        agent_data = EXCLUDED.agent_data,
                        capabilities_data = EXCLUDED.capabilities_data,
                        status = EXCLUDED.status,
                        last_heartbeat = EXCLUDED.last_heartbeat,
                        updated_at = CURRENT_TIMESTAMP
                """

                await conn.execute(text(query), {
                    'agent_id': agent_info.id,
                    'agent_data': json.dumps(agent_data),
                    'capabilities_data': json.dumps(capabilities_data),
                    'status': 'available',
                    'last_heartbeat': datetime.now(datetime.timezone.utc),
                    'created_at': datetime.now(datetime.timezone.utc)
                })

                await conn.commit()
                logger.debug(f"Saved agent registration for {agent_info.id}")

        except Exception as e:
            logger.error(f"Failed to save agent registration: {e}")

    async def _remove_agent_registration(self, agent_id: str) -> None:
        """Remove agent registration from database"""
        try:
            async with self.db_pool.get_connection() as conn:
                # Mark as deleted instead of hard delete for audit trail
                query = """
                    UPDATE agent_registry
                    SET status = 'deleted', updated_at = CURRENT_TIMESTAMP
                    WHERE agent_id = :agent_id
                """

                await conn.execute(text(query), {'agent_id': agent_id})
                await conn.commit()
                logger.debug(f"Removed agent registration for {agent_id}")

        except Exception as e:
            logger.error(f"Failed to remove agent registration: {e}")

    async def get_coordination_stats(self) -> Dict[str, Any]:
        """Get coordination statistics"""
        return {
            "total_agents": len(self._agents),
            "available_agents": len([a for a in self._agents.values() if a.status == AgentStatus.AVAILABLE]),
            "busy_agents": len([a for a in self._agents.values() if a.status == AgentStatus.BUSY]),
            "offline_agents": len([a for a in self._agents.values() if a.status == AgentStatus.OFFLINE]),
            "active_assignments": len(self._task_assignments),
            "total_capabilities": len(self._capability_index),
            "assignment_history_count": len(self._assignment_history)
        }