"""
Checkpoint manager for Nova Forge workflow state management.

Provides automatic checkpointing, checkpoint versioning, and efficient
checkpoint storage and retrieval for workflow recovery.
"""

from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import time
import logging
from datetime import datetime, timedelta
import uuid
import hashlib
import json
import gzip
import threading
from collections import defaultdict, deque

from .state_machine import WorkflowState, StateType

logger = logging.getLogger(__name__)


class CheckpointStrategy(Enum):
    """Checkpoint creation strategies."""
    TIME_BASED = "time_based"           # Create checkpoints at regular intervals
    STATE_BASED = "state_based"         # Create checkpoints on state changes
    OPERATION_BASED = "operation_based" # Create checkpoints after N operations
    ADAPTIVE = "adaptive"               # Adaptive strategy based on workflow characteristics
    MANUAL = "manual"                   # Manual checkpoint creation only


class CheckpointCompression(Enum):
    """Checkpoint compression methods."""
    NONE = "none"
    GZIP = "gzip"
    LZ4 = "lz4"


@dataclass
class CheckpointMetadata:
    """Metadata for a checkpoint."""
    checkpoint_id: str
    workflow_id: str
    state_version: int
    created_at: datetime
    size_bytes: int
    compressed: bool
    compression_type: Optional[CheckpointCompression] = None
    parent_checkpoint_id: Optional[str] = None
    tags: Set[str] = field(default_factory=set)
    custom_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Checkpoint:
    """Represents a workflow state checkpoint."""
    metadata: CheckpointMetadata
    state_data: bytes
    delta_from_parent: Optional[bytes] = None
    verification_hash: Optional[str] = None

    def __post_init__(self):
        """Calculate verification hash after creation."""
        if not self.verification_hash:
            self.verification_hash = self._calculate_hash()

    def _calculate_hash(self) -> str:
        """Calculate SHA-256 hash for checkpoint verification."""
        hasher = hashlib.sha256()
        hasher.update(self.state_data)
        if self.delta_from_parent:
            hasher.update(self.delta_from_parent)
        return hasher.hexdigest()

    def verify_integrity(self) -> bool:
        """Verify checkpoint integrity using hash."""
        return self._calculate_hash() == self.verification_hash


@dataclass
class CheckpointConfig:
    """Configuration for checkpoint management."""
    strategy: CheckpointStrategy = CheckpointStrategy.ADAPTIVE
    time_interval: timedelta = timedelta(minutes=5)
    operation_threshold: int = 10
    max_checkpoints_per_workflow: int = 100
    compression: CheckpointCompression = CheckpointCompression.GZIP
    enable_delta_checkpoints: bool = True
    cleanup_interval: timedelta = timedelta(hours=1)
    retention_period: timedelta = timedelta(days=30)
    auto_cleanup: bool = True


@dataclass
class CheckpointStats:
    """Statistics about checkpoint operations."""
    total_checkpoints: int = 0
    checkpoints_created: int = 0
    checkpoints_restored: int = 0
    total_storage_bytes: int = 0
    compression_ratio: float = 0.0
    avg_checkpoint_size: float = 0.0
    last_cleanup: Optional[datetime] = None


class CheckpointManager:
    """
    Advanced checkpoint manager for workflow state persistence.

    Provides automatic checkpointing with configurable strategies,
    compression, delta checkpoints, and efficient storage management.
    """

    def __init__(self, config: Optional[CheckpointConfig] = None):
        self.config = config or CheckpointConfig()

        # Storage
        self.checkpoints: Dict[str, Checkpoint] = {}  # checkpoint_id -> checkpoint
        self.workflow_checkpoints: Dict[str, List[str]] = defaultdict(list)  # workflow_id -> [checkpoint_ids]
        self.checkpoint_metadata: Dict[str, CheckpointMetadata] = {}

        # State tracking
        self.last_checkpoint_time: Dict[str, datetime] = {}
        self.operation_counts: Dict[str, int] = defaultdict(int)
        self.checkpoint_triggers: Dict[str, List[Callable]] = defaultdict(list)

        # Statistics
        self.stats = CheckpointStats()

        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        self._auto_checkpoint_task: Optional[asyncio.Task] = None
        self._running = False
        self._lock = threading.RLock()

    async def start(self) -> None:
        """Start the checkpoint manager."""
        if self._running:
            return

        self._running = True

        # Start background tasks
        if self.config.auto_cleanup:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

        if self.config.strategy == CheckpointStrategy.TIME_BASED:
            self._auto_checkpoint_task = asyncio.create_task(self._auto_checkpoint_loop())

        logger.info("Checkpoint manager started")

    async def stop(self) -> None:
        """Stop the checkpoint manager."""
        if not self._running:
            return

        self._running = False

        # Cancel background tasks
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        if self._auto_checkpoint_task:
            self._auto_checkpoint_task.cancel()
            try:
                await self._auto_checkpoint_task
            except asyncio.CancelledError:
                pass

        logger.info("Checkpoint manager stopped")

    async def create_checkpoint(self,
                               workflow_state: WorkflowState,
                               tags: Optional[Set[str]] = None,
                               custom_metadata: Optional[Dict[str, Any]] = None,
                               force: bool = False) -> str:
        """
        Create a checkpoint for a workflow state.

        Args:
            workflow_state: The workflow state to checkpoint
            tags: Optional tags for the checkpoint
            custom_metadata: Optional custom metadata
            force: Force checkpoint creation regardless of strategy

        Returns:
            Checkpoint ID
        """
        try:
            with self._lock:
                workflow_id = workflow_state.workflow_id

                # Check if checkpoint should be created
                if not force and not await self._should_create_checkpoint(workflow_state):
                    return None

                # Generate checkpoint ID
                checkpoint_id = str(uuid.uuid4())

                # Serialize state data
                state_json = json.dumps(workflow_state.to_dict(), default=str)
                state_bytes = state_json.encode('utf-8')

                # Apply compression if configured
                compressed_data, compression_type = await self._compress_data(state_bytes)

                # Create delta if enabled and parent exists
                delta_data = None
                parent_checkpoint_id = None
                if (self.config.enable_delta_checkpoints and
                    workflow_id in self.workflow_checkpoints and
                    self.workflow_checkpoints[workflow_id]):

                    parent_checkpoint_id = self.workflow_checkpoints[workflow_id][-1]
                    delta_data = await self._create_delta(workflow_id, compressed_data)

                # Create metadata
                metadata = CheckpointMetadata(
                    checkpoint_id=checkpoint_id,
                    workflow_id=workflow_id,
                    state_version=workflow_state.version,
                    created_at=datetime.now(),
                    size_bytes=len(compressed_data),
                    compressed=compression_type != CheckpointCompression.NONE,
                    compression_type=compression_type,
                    parent_checkpoint_id=parent_checkpoint_id,
                    tags=tags or set(),
                    custom_metadata=custom_metadata or {}
                )

                # Create checkpoint
                checkpoint = Checkpoint(
                    metadata=metadata,
                    state_data=compressed_data,
                    delta_from_parent=delta_data
                )

                # Store checkpoint
                self.checkpoints[checkpoint_id] = checkpoint
                self.checkpoint_metadata[checkpoint_id] = metadata
                self.workflow_checkpoints[workflow_id].append(checkpoint_id)

                # Update tracking
                self.last_checkpoint_time[workflow_id] = datetime.now()
                self.operation_counts[workflow_id] = 0

                # Update statistics
                self.stats.checkpoints_created += 1
                self.stats.total_checkpoints += 1
                self.stats.total_storage_bytes += len(compressed_data)

                if len(state_bytes) > 0:
                    compression_ratio = len(compressed_data) / len(state_bytes)
                    self.stats.compression_ratio = (
                        (self.stats.compression_ratio * (self.stats.checkpoints_created - 1) + compression_ratio) /
                        self.stats.checkpoints_created
                    )

                # Cleanup old checkpoints if needed
                await self._cleanup_workflow_checkpoints(workflow_id)

                # Trigger checkpoint handlers
                await self._trigger_checkpoint_handlers(workflow_id, checkpoint_id)

                logger.info(f"Created checkpoint {checkpoint_id} for workflow {workflow_id}")
                return checkpoint_id

        except Exception as e:
            logger.error(f"Failed to create checkpoint: {e}")
            raise

    async def restore_checkpoint(self, checkpoint_id: str) -> Optional[WorkflowState]:
        """
        Restore a workflow state from a checkpoint.

        Args:
            checkpoint_id: ID of the checkpoint to restore

        Returns:
            Restored workflow state or None if not found
        """
        try:
            with self._lock:
                if checkpoint_id not in self.checkpoints:
                    logger.warning(f"Checkpoint {checkpoint_id} not found")
                    return None

                checkpoint = self.checkpoints[checkpoint_id]

                # Verify checkpoint integrity
                if not checkpoint.verify_integrity():
                    logger.error(f"Checkpoint {checkpoint_id} integrity check failed")
                    return None

                # Reconstruct full state data
                state_data = await self._reconstruct_state_data(checkpoint)

                # Decompress if needed
                if checkpoint.metadata.compressed:
                    state_data = await self._decompress_data(
                        state_data,
                        checkpoint.metadata.compression_type
                    )

                # Deserialize state
                state_json = state_data.decode('utf-8')
                state_dict = json.loads(state_json)
                workflow_state = WorkflowState.from_dict(state_dict)

                # Update statistics
                self.stats.checkpoints_restored += 1

                logger.info(f"Restored checkpoint {checkpoint_id}")
                return workflow_state

        except Exception as e:
            logger.error(f"Failed to restore checkpoint {checkpoint_id}: {e}")
            return None

    async def get_workflow_checkpoints(self, workflow_id: str) -> List[CheckpointMetadata]:
        """Get all checkpoints for a workflow."""
        with self._lock:
            checkpoint_ids = self.workflow_checkpoints.get(workflow_id, [])
            return [
                self.checkpoint_metadata[cid]
                for cid in checkpoint_ids
                if cid in self.checkpoint_metadata
            ]

    async def get_latest_checkpoint(self, workflow_id: str) -> Optional[CheckpointMetadata]:
        """Get the latest checkpoint for a workflow."""
        checkpoints = await self.get_workflow_checkpoints(workflow_id)
        if not checkpoints:
            return None
        return max(checkpoints, key=lambda c: c.created_at)

    async def delete_checkpoint(self, checkpoint_id: str) -> bool:
        """Delete a specific checkpoint."""
        try:
            with self._lock:
                if checkpoint_id not in self.checkpoints:
                    return False

                checkpoint = self.checkpoints[checkpoint_id]
                workflow_id = checkpoint.metadata.workflow_id

                # Remove from storage
                del self.checkpoints[checkpoint_id]
                del self.checkpoint_metadata[checkpoint_id]

                # Remove from workflow tracking
                if workflow_id in self.workflow_checkpoints:
                    self.workflow_checkpoints[workflow_id] = [
                        cid for cid in self.workflow_checkpoints[workflow_id]
                        if cid != checkpoint_id
                    ]

                # Update statistics
                self.stats.total_checkpoints -= 1
                self.stats.total_storage_bytes -= checkpoint.metadata.size_bytes

                logger.info(f"Deleted checkpoint {checkpoint_id}")
                return True

        except Exception as e:
            logger.error(f"Failed to delete checkpoint {checkpoint_id}: {e}")
            return False

    async def cleanup_workflow_checkpoints(self, workflow_id: str, keep_count: int = 10) -> int:
        """Clean up old checkpoints for a workflow, keeping the most recent ones."""
        with self._lock:
            return await self._cleanup_workflow_checkpoints(workflow_id, keep_count)

    async def register_checkpoint_trigger(self,
                                        workflow_id: str,
                                        trigger: Callable[[WorkflowState], bool]) -> None:
        """Register a custom trigger for checkpoint creation."""
        self.checkpoint_triggers[workflow_id].append(trigger)

    async def get_checkpoint_statistics(self) -> CheckpointStats:
        """Get checkpoint management statistics."""
        with self._lock:
            # Update average checkpoint size
            if self.stats.total_checkpoints > 0:
                self.stats.avg_checkpoint_size = (
                    self.stats.total_storage_bytes / self.stats.total_checkpoints
                )

            return self.stats

    async def _should_create_checkpoint(self, workflow_state: WorkflowState) -> bool:
        """Determine if a checkpoint should be created based on strategy."""
        workflow_id = workflow_state.workflow_id

        if self.config.strategy == CheckpointStrategy.MANUAL:
            return False

        elif self.config.strategy == CheckpointStrategy.TIME_BASED:
            last_checkpoint = self.last_checkpoint_time.get(workflow_id)
            if not last_checkpoint:
                return True
            return (datetime.now() - last_checkpoint) >= self.config.time_interval

        elif self.config.strategy == CheckpointStrategy.STATE_BASED:
            # Create checkpoint on significant state changes
            return workflow_state.state_type in {
                StateType.RUNNING, StateType.WAITING, StateType.SUSPENDED,
                StateType.COMPLETED, StateType.FAILED
            }

        elif self.config.strategy == CheckpointStrategy.OPERATION_BASED:
            self.operation_counts[workflow_id] += 1
            return self.operation_counts[workflow_id] >= self.config.operation_threshold

        elif self.config.strategy == CheckpointStrategy.ADAPTIVE:
            # Adaptive strategy considering multiple factors
            return await self._adaptive_checkpoint_decision(workflow_state)

        return False

    async def _adaptive_checkpoint_decision(self, workflow_state: WorkflowState) -> bool:
        """Make adaptive checkpoint decision based on workflow characteristics."""
        workflow_id = workflow_state.workflow_id

        # Time factor
        last_checkpoint = self.last_checkpoint_time.get(workflow_id)
        time_factor = 0
        if last_checkpoint:
            time_since_last = (datetime.now() - last_checkpoint).total_seconds()
            time_factor = min(1.0, time_since_last / self.config.time_interval.total_seconds())

        # State change factor
        state_factor = 1.0 if workflow_state.state_type in {
            StateType.RUNNING, StateType.COMPLETED, StateType.FAILED
        } else 0.3

        # Operation factor
        operation_factor = min(1.0, self.operation_counts[workflow_id] / self.config.operation_threshold)

        # Data size factor (larger states checkpoint more frequently)
        data_size = len(json.dumps(workflow_state.data, default=str))
        size_factor = min(1.0, data_size / 10000)  # 10KB baseline

        # Combined decision score
        score = (time_factor * 0.3 + state_factor * 0.4 +
                operation_factor * 0.2 + size_factor * 0.1)

        return score >= 0.7  # Threshold for checkpoint creation

    async def _compress_data(self, data: bytes) -> Tuple[bytes, CheckpointCompression]:
        """Compress checkpoint data based on configuration."""
        if self.config.compression == CheckpointCompression.NONE:
            return data, CheckpointCompression.NONE

        elif self.config.compression == CheckpointCompression.GZIP:
            compressed = gzip.compress(data)
            return compressed, CheckpointCompression.GZIP

        # For LZ4, we'd need to import lz4 library
        # elif self.config.compression == CheckpointCompression.LZ4:
        #     import lz4.frame
        #     compressed = lz4.frame.compress(data)
        #     return compressed, CheckpointCompression.LZ4

        return data, CheckpointCompression.NONE

    async def _decompress_data(self, data: bytes, compression_type: CheckpointCompression) -> bytes:
        """Decompress checkpoint data."""
        if compression_type == CheckpointCompression.NONE:
            return data

        elif compression_type == CheckpointCompression.GZIP:
            return gzip.decompress(data)

        # elif compression_type == CheckpointCompression.LZ4:
        #     import lz4.frame
        #     return lz4.frame.decompress(data)

        return data

    async def _create_delta(self, workflow_id: str, current_data: bytes) -> Optional[bytes]:
        """Create delta checkpoint from previous checkpoint."""
        # Simplified delta implementation
        # In production, you might use more sophisticated diff algorithms
        checkpoints = self.workflow_checkpoints.get(workflow_id, [])
        if not checkpoints:
            return None

        # For now, return None to use full checkpoints
        # Real implementation would calculate binary or structural diffs
        return None

    async def _reconstruct_state_data(self, checkpoint: Checkpoint) -> bytes:
        """Reconstruct full state data from checkpoint and deltas."""
        if not checkpoint.delta_from_parent:
            return checkpoint.state_data

        # If using deltas, reconstruct from parent + delta
        # This is a simplified implementation
        return checkpoint.state_data

    async def _cleanup_workflow_checkpoints(self, workflow_id: str, keep_count: Optional[int] = None) -> int:
        """Clean up old checkpoints for a workflow."""
        keep_count = keep_count or self.config.max_checkpoints_per_workflow

        checkpoint_ids = self.workflow_checkpoints.get(workflow_id, [])
        if len(checkpoint_ids) <= keep_count:
            return 0

        # Sort by creation time (oldest first)
        checkpoints_with_time = [
            (cid, self.checkpoint_metadata[cid].created_at)
            for cid in checkpoint_ids
            if cid in self.checkpoint_metadata
        ]
        checkpoints_with_time.sort(key=lambda x: x[1])

        # Keep the most recent ones
        to_delete = checkpoints_with_time[:-keep_count]
        deleted_count = 0

        for checkpoint_id, _ in to_delete:
            if await self.delete_checkpoint(checkpoint_id):
                deleted_count += 1

        return deleted_count

    async def _trigger_checkpoint_handlers(self, workflow_id: str, checkpoint_id: str) -> None:
        """Trigger registered checkpoint handlers."""
        # This would be used for notifications, logging, etc.
        pass

    async def _cleanup_loop(self) -> None:
        """Background cleanup task."""
        while self._running:
            try:
                await self._perform_cleanup()
                await asyncio.sleep(self.config.cleanup_interval.total_seconds())
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
                await asyncio.sleep(60)

    async def _perform_cleanup(self) -> None:
        """Perform periodic cleanup of old checkpoints."""
        cutoff_time = datetime.now() - self.config.retention_period
        deleted_count = 0

        with self._lock:
            # Find expired checkpoints
            expired_checkpoints = [
                checkpoint_id for checkpoint_id, metadata in self.checkpoint_metadata.items()
                if metadata.created_at < cutoff_time
            ]

            # Delete expired checkpoints
            for checkpoint_id in expired_checkpoints:
                if await self.delete_checkpoint(checkpoint_id):
                    deleted_count += 1

        if deleted_count > 0:
            logger.info(f"Cleaned up {deleted_count} expired checkpoints")
            self.stats.last_cleanup = datetime.now()

    async def _auto_checkpoint_loop(self) -> None:
        """Background auto-checkpointing task for time-based strategy."""
        while self._running:
            try:
                await asyncio.sleep(self.config.time_interval.total_seconds())
                # This would need integration with the state machine
                # to get current workflow states and create checkpoints
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in auto-checkpoint loop: {e}")
                await asyncio.sleep(60)