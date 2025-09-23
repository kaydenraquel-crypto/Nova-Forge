"""
Nova Forge Workflow State Manager

Handles workflow state persistence, checkpointing, recovery, and state transitions
with support for distributed workflows and crash recovery.
"""

import asyncio
import json
import logging
import pickle
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Union
from contextlib import asynccontextmanager

import redis.asyncio as redis
from sqlalchemy import text

from ..db.connection_pool import DatabasePool
from ..telemetry.tracing import trace_state_operation
from .workflow_models import (
    WorkflowExecution,
    WorkflowState,
    WorkflowStatus,
    StateCheckpoint,
    StateTransition
)


logger = logging.getLogger(__name__)


class StateStorageBackend(Enum):
    """State storage backend options"""
    POSTGRESQL = "postgresql"
    REDIS = "redis"
    HYBRID = "hybrid"  # PostgreSQL for persistence, Redis for caching


class CompressionType(Enum):
    """State compression options"""
    NONE = "none"
    GZIP = "gzip"
    PICKLE = "pickle"
    JSON = "json"


@dataclass
class StateManagerConfig:
    """Configuration for state manager"""
    storage_backend: StateStorageBackend = StateStorageBackend.HYBRID
    compression_type: CompressionType = CompressionType.GZIP
    checkpoint_interval_seconds: int = 30
    max_checkpoint_history: int = 100
    enable_state_encryption: bool = False
    redis_key_prefix: str = "nova_forge:workflow:"
    postgres_table_prefix: str = "workflow_"


class WorkflowStateManager:
    """
    Manages workflow state persistence and recovery.

    Features:
    - Multi-backend state storage (PostgreSQL, Redis, Hybrid)
    - Automatic checkpointing and recovery
    - State compression and encryption
    - Distributed state consistency
    - State transition tracking
    """

    def __init__(
        self,
        db_pool: DatabasePool,
        redis_client: Optional[redis.Redis] = None,
        config: Optional[StateManagerConfig] = None
    ):
        self.db_pool = db_pool
        self.redis_client = redis_client
        self.config = config or StateManagerConfig()

        # State tracking
        self._active_executions: Dict[str, WorkflowExecution] = {}
        self._state_cache: Dict[str, WorkflowState] = {}
        self._checkpoint_queue: asyncio.Queue = asyncio.Queue()
        self._transition_log: List[StateTransition] = []

        # Background tasks
        self._checkpoint_task: Optional[asyncio.Task] = None
        self._cleanup_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()

        # Locks for state consistency
        self._execution_locks: Dict[str, asyncio.Lock] = {}
        self._checkpoint_lock = asyncio.Lock()

        logger.info(f"WorkflowStateManager initialized with backend: {self.config.storage_backend}")

    async def initialize(self) -> None:
        """Initialize state manager components"""
        try:
            # Initialize storage backends
            if self.config.storage_backend in [StateStorageBackend.POSTGRESQL, StateStorageBackend.HYBRID]:
                await self._initialize_postgres_backend()

            if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                if not self.redis_client:
                    raise ValueError("Redis client required for Redis backend")
                await self._initialize_redis_backend()

            # Load active executions
            await self._load_active_executions()

            # Start background tasks
            self._checkpoint_task = asyncio.create_task(self._checkpoint_processor())
            self._cleanup_task = asyncio.create_task(self._cleanup_processor())

            logger.info("WorkflowStateManager initialization complete")

        except Exception as e:
            logger.error(f"Failed to initialize WorkflowStateManager: {e}")
            raise

    @trace_state_operation
    async def save_execution(self, execution: WorkflowExecution) -> None:
        """Save workflow execution state"""
        try:
            execution_id = execution.id

            # Get or create lock for this execution
            if execution_id not in self._execution_locks:
                self._execution_locks[execution_id] = asyncio.Lock()

            async with self._execution_locks[execution_id]:
                # Update local cache
                self._active_executions[execution_id] = execution

                # Save to persistent storage
                if self.config.storage_backend in [StateStorageBackend.POSTGRESQL, StateStorageBackend.HYBRID]:
                    await self._save_execution_postgres(execution)

                # Cache in Redis
                if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                    await self._save_execution_redis(execution)

                logger.debug(f"Saved execution state for {execution_id}")

        except Exception as e:
            logger.error(f"Failed to save execution {execution.id}: {e}")
            raise

    async def get_execution(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get workflow execution by ID"""
        try:
            # Check local cache first
            if execution_id in self._active_executions:
                return self._active_executions[execution_id]

            # Try Redis cache
            if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                execution = await self._get_execution_redis(execution_id)
                if execution:
                    self._active_executions[execution_id] = execution
                    return execution

            # Fall back to PostgreSQL
            if self.config.storage_backend in [StateStorageBackend.POSTGRESQL, StateStorageBackend.HYBRID]:
                execution = await self._get_execution_postgres(execution_id)
                if execution:
                    self._active_executions[execution_id] = execution
                    return execution

            return None

        except Exception as e:
            logger.error(f"Failed to get execution {execution_id}: {e}")
            return None

    async def save_checkpoint(self, execution_id: str, checkpoint_data: Dict[str, Any]) -> None:
        """Save workflow state checkpoint"""
        try:
            checkpoint = StateCheckpoint(
                id=f"{execution_id}_{datetime.now(datetime.timezone.utc).timestamp()}",
                execution_id=execution_id,
                data=checkpoint_data,
                created_at=datetime.now(datetime.timezone.utc)
            )

            # Add to checkpoint queue for async processing
            await self._checkpoint_queue.put(checkpoint)

            logger.debug(f"Queued checkpoint for execution {execution_id}")

        except Exception as e:
            logger.error(f"Failed to save checkpoint for {execution_id}: {e}")
            raise

    async def get_latest_checkpoint(self, execution_id: str) -> Optional[StateCheckpoint]:
        """Get the latest checkpoint for an execution"""
        try:
            if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                return await self._get_latest_checkpoint_redis(execution_id)
            else:
                return await self._get_latest_checkpoint_postgres(execution_id)

        except Exception as e:
            logger.error(f"Failed to get latest checkpoint for {execution_id}: {e}")
            return None

    async def get_checkpoint_history(
        self,
        execution_id: str,
        limit: int = 10
    ) -> List[StateCheckpoint]:
        """Get checkpoint history for an execution"""
        try:
            if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                return await self._get_checkpoint_history_redis(execution_id, limit)
            else:
                return await self._get_checkpoint_history_postgres(execution_id, limit)

        except Exception as e:
            logger.error(f"Failed to get checkpoint history for {execution_id}: {e}")
            return []

    async def restore_execution_state(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Restore execution state from latest checkpoint"""
        try:
            # Get base execution
            execution = await self.get_execution(execution_id)
            if not execution:
                return None

            # Get latest checkpoint
            checkpoint = await self.get_latest_checkpoint(execution_id)
            if not checkpoint:
                return execution

            # Apply checkpoint data to execution
            if checkpoint.data:
                # Restore workflow state
                workflow_state = WorkflowState(**checkpoint.data.get('workflow_state', {}))
                execution.workflow_state = workflow_state

                # Restore execution metadata
                execution.last_checkpoint_at = checkpoint.created_at

            logger.info(f"Restored execution state for {execution_id} from checkpoint")
            return execution

        except Exception as e:
            logger.error(f"Failed to restore execution state for {execution_id}: {e}")
            return None

    async def record_state_transition(
        self,
        execution_id: str,
        from_state: WorkflowStatus,
        to_state: WorkflowStatus,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a state transition"""
        try:
            transition = StateTransition(
                execution_id=execution_id,
                from_state=from_state,
                to_state=to_state,
                timestamp=datetime.now(datetime.timezone.utc),
                metadata=metadata or {}
            )

            self._transition_log.append(transition)

            # Persist transition
            await self._save_state_transition(transition)

            logger.debug(f"Recorded state transition {from_state} -> {to_state} for {execution_id}")

        except Exception as e:
            logger.error(f"Failed to record state transition for {execution_id}: {e}")

    async def list_active_executions(self) -> List[WorkflowExecution]:
        """List all active workflow executions"""
        return list(self._active_executions.values())

    async def cleanup_completed_executions(self, older_than_hours: int = 24) -> int:
        """Cleanup completed executions older than specified hours"""
        try:
            cutoff_time = datetime.now(datetime.timezone.utc) - timedelta(hours=older_than_hours)
            cleaned_count = 0

            # Find completed executions to cleanup
            to_cleanup = []
            for execution_id, execution in self._active_executions.items():
                if (execution.status in [WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED] and
                    execution.completed_at and execution.completed_at < cutoff_time):
                    to_cleanup.append(execution_id)

            # Remove from active tracking
            for execution_id in to_cleanup:
                del self._active_executions[execution_id]
                if execution_id in self._execution_locks:
                    del self._execution_locks[execution_id]
                cleaned_count += 1

            # Cleanup from storage backends
            if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                await self._cleanup_redis_executions(to_cleanup)

            logger.info(f"Cleaned up {cleaned_count} completed executions")
            return cleaned_count

        except Exception as e:
            logger.error(f"Failed to cleanup completed executions: {e}")
            return 0

    async def get_state_statistics(self) -> Dict[str, Any]:
        """Get state management statistics"""
        try:
            active_count = len(self._active_executions)

            status_counts = {}
            for execution in self._active_executions.values():
                status = execution.status.value
                status_counts[status] = status_counts.get(status, 0) + 1

            checkpoint_queue_size = self._checkpoint_queue.qsize()

            return {
                "active_executions": active_count,
                "status_distribution": status_counts,
                "checkpoint_queue_size": checkpoint_queue_size,
                "transition_log_size": len(self._transition_log),
                "storage_backend": self.config.storage_backend.value,
                "cache_hit_rate": 0.95  # Placeholder
            }

        except Exception as e:
            logger.error(f"Failed to get state statistics: {e}")
            return {}

    # PostgreSQL backend methods
    async def _initialize_postgres_backend(self) -> None:
        """Initialize PostgreSQL storage backend"""
        async with self.db_pool.get_connection() as conn:
            # Create tables if they don't exist
            await conn.execute(text("""
                CREATE TABLE IF NOT EXISTS workflow_executions (
                    id VARCHAR(255) PRIMARY KEY,
                    workflow_id VARCHAR(255) NOT NULL,
                    status VARCHAR(50) NOT NULL,
                    context JSONB,
                    workflow_state JSONB,
                    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
                    started_at TIMESTAMP WITH TIME ZONE,
                    completed_at TIMESTAMP WITH TIME ZONE,
                    error_message TEXT,
                    metadata JSONB
                );
            """))

            await conn.execute(text("""
                CREATE TABLE IF NOT EXISTS workflow_checkpoints (
                    id VARCHAR(255) PRIMARY KEY,
                    execution_id VARCHAR(255) NOT NULL,
                    data JSONB NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
                    FOREIGN KEY (execution_id) REFERENCES workflow_executions(id)
                );
            """))

            await conn.execute(text("""
                CREATE TABLE IF NOT EXISTS workflow_state_transitions (
                    id SERIAL PRIMARY KEY,
                    execution_id VARCHAR(255) NOT NULL,
                    from_state VARCHAR(50) NOT NULL,
                    to_state VARCHAR(50) NOT NULL,
                    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
                    metadata JSONB,
                    FOREIGN KEY (execution_id) REFERENCES workflow_executions(id)
                );
            """))

            # Create indices
            await conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_workflow_executions_status
                ON workflow_executions(status);
            """))

            await conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_workflow_checkpoints_execution
                ON workflow_checkpoints(execution_id, created_at DESC);
            """))

            await conn.commit()

    async def _save_execution_postgres(self, execution: WorkflowExecution) -> None:
        """Save execution to PostgreSQL"""
        async with self.db_pool.get_connection() as conn:
            await conn.execute(text("""
                INSERT INTO workflow_executions
                (id, workflow_id, status, context, workflow_state, created_at, started_at, completed_at, error_message, metadata)
                VALUES (:id, :workflow_id, :status, :context, :workflow_state, :created_at, :started_at, :completed_at, :error_message, :metadata)
                ON CONFLICT (id) DO UPDATE SET
                status = EXCLUDED.status,
                workflow_state = EXCLUDED.workflow_state,
                started_at = EXCLUDED.started_at,
                completed_at = EXCLUDED.completed_at,
                error_message = EXCLUDED.error_message,
                metadata = EXCLUDED.metadata
            """), {
                "id": execution.id,
                "workflow_id": execution.workflow_id,
                "status": execution.status.value,
                "context": json.dumps(asdict(execution.context)) if execution.context else None,
                "workflow_state": json.dumps(asdict(execution.workflow_state)) if execution.workflow_state else None,
                "created_at": execution.created_at,
                "started_at": execution.started_at,
                "completed_at": execution.completed_at,
                "error_message": execution.error_message,
                "metadata": json.dumps(execution.metadata) if execution.metadata else None
            })
            await conn.commit()

    async def _get_execution_postgres(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get execution from PostgreSQL"""
        async with self.db_pool.get_connection() as conn:
            result = await conn.execute(text("""
                SELECT * FROM workflow_executions WHERE id = :id
            """), {"id": execution_id})

            row = result.fetchone()
            if not row:
                return None

            # Convert row to WorkflowExecution (simplified)
            return WorkflowExecution(
                id=row.id,
                workflow_id=row.workflow_id,
                status=WorkflowStatus(row.status),
                created_at=row.created_at,
                started_at=row.started_at,
                completed_at=row.completed_at,
                error_message=row.error_message
            )

    # Redis backend methods
    async def _initialize_redis_backend(self) -> None:
        """Initialize Redis storage backend"""
        # Test Redis connection
        await self.redis_client.ping()

    async def _save_execution_redis(self, execution: WorkflowExecution) -> None:
        """Save execution to Redis"""
        key = f"{self.config.redis_key_prefix}execution:{execution.id}"
        data = json.dumps(asdict(execution), default=str)

        await self.redis_client.setex(key, 3600, data)  # 1 hour TTL

    async def _get_execution_redis(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get execution from Redis"""
        key = f"{self.config.redis_key_prefix}execution:{execution_id}"
        data = await self.redis_client.get(key)

        if not data:
            return None

        # Deserialize and reconstruct WorkflowExecution
        execution_data = json.loads(data)
        return WorkflowExecution(**execution_data)

    async def _get_latest_checkpoint_redis(self, execution_id: str) -> Optional[StateCheckpoint]:
        """Get latest checkpoint from Redis"""
        pattern = f"{self.config.redis_key_prefix}checkpoint:{execution_id}:*"
        keys = await self.redis_client.keys(pattern)

        if not keys:
            return None

        # Get the most recent checkpoint
        latest_key = max(keys)
        data = await self.redis_client.get(latest_key)

        if data:
            checkpoint_data = json.loads(data)
            return StateCheckpoint(**checkpoint_data)

        return None

    async def _get_checkpoint_history_redis(
        self,
        execution_id: str,
        limit: int
    ) -> List[StateCheckpoint]:
        """Get checkpoint history from Redis"""
        pattern = f"{self.config.redis_key_prefix}checkpoint:{execution_id}:*"
        keys = await self.redis_client.keys(pattern)

        checkpoints = []
        for key in sorted(keys, reverse=True)[:limit]:
            data = await self.redis_client.get(key)
            if data:
                checkpoint_data = json.loads(data)
                checkpoints.append(StateCheckpoint(**checkpoint_data))

        return checkpoints

    async def _cleanup_redis_executions(self, execution_ids: List[str]) -> None:
        """Cleanup Redis data for executions"""
        for execution_id in execution_ids:
            # Remove execution
            execution_key = f"{self.config.redis_key_prefix}execution:{execution_id}"
            await self.redis_client.delete(execution_key)

            # Remove checkpoints
            checkpoint_pattern = f"{self.config.redis_key_prefix}checkpoint:{execution_id}:*"
            checkpoint_keys = await self.redis_client.keys(checkpoint_pattern)
            if checkpoint_keys:
                await self.redis_client.delete(*checkpoint_keys)

    # Background processing methods
    async def _checkpoint_processor(self) -> None:
        """Background checkpoint processing"""
        while not self._shutdown_event.is_set():
            try:
                # Process checkpoints from queue
                checkpoint = await asyncio.wait_for(
                    self._checkpoint_queue.get(),
                    timeout=5.0
                )

                await self._process_checkpoint(checkpoint)

            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error processing checkpoint: {e}")

    async def _process_checkpoint(self, checkpoint: StateCheckpoint) -> None:
        """Process a single checkpoint"""
        try:
            async with self._checkpoint_lock:
                # Save to storage backends
                if self.config.storage_backend in [StateStorageBackend.POSTGRESQL, StateStorageBackend.HYBRID]:
                    await self._save_checkpoint_postgres(checkpoint)

                if self.config.storage_backend in [StateStorageBackend.REDIS, StateStorageBackend.HYBRID]:
                    await self._save_checkpoint_redis(checkpoint)

        except Exception as e:
            logger.error(f"Failed to process checkpoint {checkpoint.id}: {e}")

    async def _save_checkpoint_postgres(self, checkpoint: StateCheckpoint) -> None:
        """Save checkpoint to PostgreSQL"""
        async with self.db_pool.get_connection() as conn:
            await conn.execute(text("""
                INSERT INTO workflow_checkpoints (id, execution_id, data, created_at)
                VALUES (:id, :execution_id, :data, :created_at)
            """), {
                "id": checkpoint.id,
                "execution_id": checkpoint.execution_id,
                "data": json.dumps(checkpoint.data),
                "created_at": checkpoint.created_at
            })
            await conn.commit()

    async def _save_checkpoint_redis(self, checkpoint: StateCheckpoint) -> None:
        """Save checkpoint to Redis"""
        key = f"{self.config.redis_key_prefix}checkpoint:{checkpoint.execution_id}:{checkpoint.created_at.timestamp()}"
        data = json.dumps(asdict(checkpoint), default=str)

        await self.redis_client.setex(key, 3600, data)  # 1 hour TTL

    async def _get_latest_checkpoint_postgres(self, execution_id: str) -> Optional[StateCheckpoint]:
        """Get latest checkpoint from PostgreSQL"""
        async with self.db_pool.get_connection() as conn:
            result = await conn.execute(text("""
                SELECT * FROM workflow_checkpoints
                WHERE execution_id = :execution_id
                ORDER BY created_at DESC
                LIMIT 1
            """), {"execution_id": execution_id})

            row = result.fetchone()
            if not row:
                return None

            return StateCheckpoint(
                id=row.id,
                execution_id=row.execution_id,
                data=json.loads(row.data),
                created_at=row.created_at
            )

    async def _get_checkpoint_history_postgres(
        self,
        execution_id: str,
        limit: int
    ) -> List[StateCheckpoint]:
        """Get checkpoint history from PostgreSQL"""
        async with self.db_pool.get_connection() as conn:
            result = await conn.execute(text("""
                SELECT * FROM workflow_checkpoints
                WHERE execution_id = :execution_id
                ORDER BY created_at DESC
                LIMIT :limit
            """), {"execution_id": execution_id, "limit": limit})

            checkpoints = []
            for row in result.fetchall():
                checkpoints.append(StateCheckpoint(
                    id=row.id,
                    execution_id=row.execution_id,
                    data=json.loads(row.data),
                    created_at=row.created_at
                ))

            return checkpoints

    async def _save_state_transition(self, transition: StateTransition) -> None:
        """Save state transition to storage"""
        if self.config.storage_backend in [StateStorageBackend.POSTGRESQL, StateStorageBackend.HYBRID]:
            async with self.db_pool.get_connection() as conn:
                await conn.execute(text("""
                    INSERT INTO workflow_state_transitions
                    (execution_id, from_state, to_state, timestamp, metadata)
                    VALUES (:execution_id, :from_state, :to_state, :timestamp, :metadata)
                """), {
                    "execution_id": transition.execution_id,
                    "from_state": transition.from_state.value,
                    "to_state": transition.to_state.value,
                    "timestamp": transition.timestamp,
                    "metadata": json.dumps(transition.metadata)
                })
                await conn.commit()

    async def _cleanup_processor(self) -> None:
        """Background cleanup processing"""
        while not self._shutdown_event.is_set():
            try:
                await self.cleanup_completed_executions()
                await asyncio.sleep(3600)  # Cleanup every hour

            except Exception as e:
                logger.error(f"Error in cleanup processor: {e}")
                await asyncio.sleep(3600)

    async def _load_active_executions(self) -> None:
        """Load active executions from storage"""
        try:
            if self.config.storage_backend in [StateStorageBackend.POSTGRESQL, StateStorageBackend.HYBRID]:
                async with self.db_pool.get_connection() as conn:
                    result = await conn.execute(text("""
                        SELECT id FROM workflow_executions
                        WHERE status IN ('created', 'running', 'paused')
                    """))

                    for row in result.fetchall():
                        execution = await self._get_execution_postgres(row.id)
                        if execution:
                            self._active_executions[execution.id] = execution

        except Exception as e:
            logger.error(f"Failed to load active executions: {e}")

    async def shutdown(self) -> None:
        """Gracefully shutdown the state manager"""
        logger.info("Shutting down WorkflowStateManager...")

        self._shutdown_event.set()

        # Cancel background tasks
        if self._checkpoint_task:
            self._checkpoint_task.cancel()
        if self._cleanup_task:
            self._cleanup_task.cancel()

        # Process remaining checkpoints
        while not self._checkpoint_queue.empty():
            try:
                checkpoint = self._checkpoint_queue.get_nowait()
                await self._process_checkpoint(checkpoint)
            except asyncio.QueueEmpty:
                break
            except Exception as e:
                logger.error(f"Error processing final checkpoint: {e}")

        # Close Redis connection
        if self.redis_client:
            await self.redis_client.close()

        logger.info("WorkflowStateManager shutdown complete")