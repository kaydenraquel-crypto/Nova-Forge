"""
Hybrid state store combining Redis and PostgreSQL for Nova Forge.

Provides the best of both worlds: Redis for high-performance caching
and PostgreSQL for persistent, ACID-compliant storage.
"""

from typing import Dict, List, Optional, Any, Tuple
import asyncio
import logging
from datetime import datetime, timedelta
import json

from .redis_store import RedisStateStore
from .postgres_store import PostgresStateStore
from ..state_machine import WorkflowState

logger = logging.getLogger(__name__)


class CacheStrategy:
    """Cache strategy configurations."""
    WRITE_THROUGH = "write_through"      # Write to both simultaneously
    WRITE_BEHIND = "write_behind"        # Write to Redis first, PostgreSQL async
    CACHE_ASIDE = "cache_aside"          # Cache on read miss
    REFRESH_AHEAD = "refresh_ahead"      # Proactive cache refresh


class HybridStateStore:
    """
    Hybrid state store combining Redis and PostgreSQL.

    Provides high-performance caching with Redis and persistent storage
    with PostgreSQL, including intelligent cache management and failover.
    """

    def __init__(self,
                 redis_store: RedisStateStore,
                 postgres_store: PostgresStateStore,
                 cache_strategy: str = CacheStrategy.WRITE_THROUGH,
                 cache_ttl: int = 3600,  # 1 hour default
                 enable_cache_warmup: bool = True,
                 enable_failover: bool = True,
                 write_behind_interval: float = 30.0):  # seconds
        self.redis_store = redis_store
        self.postgres_store = postgres_store
        self.cache_strategy = cache_strategy
        self.cache_ttl = cache_ttl
        self.enable_cache_warmup = enable_cache_warmup
        self.enable_failover = enable_failover
        self.write_behind_interval = write_behind_interval

        # Write-behind queue
        self.write_behind_queue: Dict[str, WorkflowState] = {}
        self.write_behind_task: Optional[asyncio.Task] = None

        # Statistics
        self.cache_stats = {
            'hits': 0,
            'misses': 0,
            'writes': 0,
            'errors': 0
        }

        self._running = False

    async def start(self) -> None:
        """Start the hybrid store."""
        try:
            # Connect to both stores
            await self.redis_store.connect()
            await self.postgres_store.connect()

            self._running = True

            # Start write-behind task if needed
            if self.cache_strategy == CacheStrategy.WRITE_BEHIND:
                self.write_behind_task = asyncio.create_task(self._write_behind_loop())

            # Warm up cache if enabled
            if self.enable_cache_warmup:
                await self._warm_up_cache()

            logger.info("Hybrid state store started")

        except Exception as e:
            logger.error(f"Failed to start hybrid store: {e}")
            raise

    async def stop(self) -> None:
        """Stop the hybrid store."""
        try:
            self._running = False

            # Stop write-behind task
            if self.write_behind_task:
                self.write_behind_task.cancel()
                try:
                    await self.write_behind_task
                except asyncio.CancelledError:
                    pass

            # Flush write-behind queue
            if self.write_behind_queue:
                await self._flush_write_behind_queue()

            # Disconnect from stores
            await self.redis_store.disconnect()
            await self.postgres_store.disconnect()

            logger.info("Hybrid state store stopped")

        except Exception as e:
            logger.error(f"Error stopping hybrid store: {e}")

    async def store_state(self,
                         workflow_id: str,
                         state: WorkflowState,
                         metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Store workflow state using the configured strategy.

        Args:
            workflow_id: Workflow identifier
            state: WorkflowState to store
            metadata: Additional metadata

        Returns:
            Success status
        """
        try:
            self.cache_stats['writes'] += 1

            if self.cache_strategy == CacheStrategy.WRITE_THROUGH:
                return await self._write_through(workflow_id, state, metadata)

            elif self.cache_strategy == CacheStrategy.WRITE_BEHIND:
                return await self._write_behind(workflow_id, state, metadata)

            elif self.cache_strategy == CacheStrategy.CACHE_ASIDE:
                return await self._cache_aside_write(workflow_id, state, metadata)

            elif self.cache_strategy == CacheStrategy.REFRESH_AHEAD:
                return await self._refresh_ahead_write(workflow_id, state, metadata)

            else:
                # Default to write-through
                return await self._write_through(workflow_id, state, metadata)

        except Exception as e:
            self.cache_stats['errors'] += 1
            logger.error(f"Failed to store state for workflow {workflow_id}: {e}")
            return False

    async def retrieve_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """
        Retrieve workflow state with cache management.

        Args:
            workflow_id: Workflow identifier

        Returns:
            WorkflowState or None if not found
        """
        try:
            # Try Redis first (cache)
            state = await self.redis_store.retrieve_state(workflow_id)

            if state:
                self.cache_stats['hits'] += 1
                logger.debug(f"Cache hit for workflow {workflow_id}")
                return state

            # Cache miss - try PostgreSQL
            self.cache_stats['misses'] += 1
            logger.debug(f"Cache miss for workflow {workflow_id}")

            state = await self.postgres_store.retrieve_state(workflow_id)

            if state:
                # Update cache for future reads
                if self.cache_strategy in [CacheStrategy.CACHE_ASIDE, CacheStrategy.REFRESH_AHEAD]:
                    await self._update_cache(workflow_id, state)

            return state

        except Exception as e:
            self.cache_stats['errors'] += 1
            logger.error(f"Failed to retrieve state for workflow {workflow_id}: {e}")

            # Failover logic
            if self.enable_failover:
                return await self._failover_retrieve(workflow_id)

            return None

    async def delete_state(self, workflow_id: str) -> bool:
        """
        Delete workflow state from both stores.

        Args:
            workflow_id: Workflow identifier

        Returns:
            Success status
        """
        try:
            # Delete from both stores
            redis_success = await self.redis_store.delete_state(workflow_id)
            postgres_success = await self.postgres_store.delete_state(workflow_id)

            # Remove from write-behind queue if present
            self.write_behind_queue.pop(workflow_id, None)

            # Consider successful if either store succeeded
            return redis_success or postgres_success

        except Exception as e:
            self.cache_stats['errors'] += 1
            logger.error(f"Failed to delete state for workflow {workflow_id}: {e}")
            return False

    async def list_workflows(self,
                           state_type_filter: Optional[str] = None,
                           limit: int = 100,
                           offset: int = 0,
                           use_cache: bool = False) -> List[Dict[str, Any]]:
        """
        List workflows, optionally using cache for metadata.

        Args:
            state_type_filter: Filter by state type
            limit: Maximum number of results
            offset: Offset for pagination
            use_cache: Whether to use Redis for listing (faster but potentially stale)

        Returns:
            List of workflow metadata
        """
        try:
            if use_cache:
                # Try Redis first for faster response
                workflows = await self.redis_store.list_workflows(
                    state_type_filter, limit, offset
                )
                if workflows:
                    return workflows

            # Fallback to PostgreSQL for authoritative data
            return await self.postgres_store.list_workflows(
                state_type_filter, limit, offset
            )

        except Exception as e:
            logger.error(f"Failed to list workflows: {e}")
            return []

    async def search_workflows(self,
                             search_query: str,
                             search_fields: List[str] = None,
                             limit: int = 100) -> List[Dict[str, Any]]:
        """Search workflows using PostgreSQL full-text search."""
        try:
            return await self.postgres_store.search_workflows(
                search_query, search_fields, limit
            )
        except Exception as e:
            logger.error(f"Failed to search workflows: {e}")
            return []

    async def get_state_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics from both stores."""
        try:
            # Get statistics from both stores
            redis_stats = await self.redis_store.get_state_statistics()
            postgres_stats = await self.postgres_store.get_state_statistics()

            # Calculate cache hit ratio
            total_reads = self.cache_stats['hits'] + self.cache_stats['misses']
            hit_ratio = self.cache_stats['hits'] / total_reads if total_reads > 0 else 0

            return {
                'cache_statistics': {
                    'hit_ratio': hit_ratio,
                    'total_hits': self.cache_stats['hits'],
                    'total_misses': self.cache_stats['misses'],
                    'total_writes': self.cache_stats['writes'],
                    'total_errors': self.cache_stats['errors'],
                    'write_behind_queue_size': len(self.write_behind_queue)
                },
                'redis_statistics': redis_stats,
                'postgres_statistics': postgres_stats,
                'hybrid_config': {
                    'cache_strategy': self.cache_strategy,
                    'cache_ttl': self.cache_ttl,
                    'failover_enabled': self.enable_failover,
                    'cache_warmup_enabled': self.enable_cache_warmup
                }
            }

        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
            return {}

    async def cleanup_expired_states(self) -> Tuple[int, int]:
        """
        Clean up expired states from both stores.

        Returns:
            Tuple of (redis_cleaned_count, postgres_cleaned_count)
        """
        try:
            # Clean up both stores in parallel
            redis_task = asyncio.create_task(self.redis_store.cleanup_expired_states())
            postgres_task = asyncio.create_task(self.postgres_store.cleanup_expired_states())

            redis_cleaned, postgres_cleaned = await asyncio.gather(
                redis_task, postgres_task, return_exceptions=True
            )

            # Handle exceptions
            if isinstance(redis_cleaned, Exception):
                logger.error(f"Redis cleanup failed: {redis_cleaned}")
                redis_cleaned = 0

            if isinstance(postgres_cleaned, Exception):
                logger.error(f"PostgreSQL cleanup failed: {postgres_cleaned}")
                postgres_cleaned = 0

            return redis_cleaned, postgres_cleaned

        except Exception as e:
            logger.error(f"Failed to cleanup expired states: {e}")
            return 0, 0

    async def invalidate_cache(self, workflow_id: str) -> bool:
        """Invalidate cache entry for a specific workflow."""
        try:
            return await self.redis_store.delete_state(workflow_id)
        except Exception as e:
            logger.error(f"Failed to invalidate cache for workflow {workflow_id}: {e}")
            return False

    async def refresh_cache(self, workflow_id: str) -> bool:
        """Refresh cache entry from persistent store."""
        try:
            # Get latest state from PostgreSQL
            state = await self.postgres_store.retrieve_state(workflow_id)
            if not state:
                return False

            # Update cache
            return await self._update_cache(workflow_id, state)

        except Exception as e:
            logger.error(f"Failed to refresh cache for workflow {workflow_id}: {e}")
            return False

    async def _write_through(self,
                           workflow_id: str,
                           state: WorkflowState,
                           metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Write-through strategy: write to both stores simultaneously."""
        try:
            # Write to both stores in parallel
            redis_task = asyncio.create_task(
                self.redis_store.store_state(workflow_id, state, self.cache_ttl)
            )
            postgres_task = asyncio.create_task(
                self.postgres_store.store_state(workflow_id, state, metadata)
            )

            redis_success, postgres_success = await asyncio.gather(
                redis_task, postgres_task, return_exceptions=True
            )

            # Handle exceptions
            if isinstance(redis_success, Exception):
                logger.warning(f"Redis write failed: {redis_success}")
                redis_success = False

            if isinstance(postgres_success, Exception):
                logger.error(f"PostgreSQL write failed: {postgres_success}")
                postgres_success = False

            # Success if at least PostgreSQL succeeded (authoritative store)
            return postgres_success

        except Exception as e:
            logger.error(f"Write-through failed for workflow {workflow_id}: {e}")
            return False

    async def _write_behind(self,
                          workflow_id: str,
                          state: WorkflowState,
                          metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Write-behind strategy: write to Redis immediately, PostgreSQL async."""
        try:
            # Write to Redis immediately
            redis_success = await self.redis_store.store_state(workflow_id, state, self.cache_ttl)

            if redis_success:
                # Queue for async write to PostgreSQL
                self.write_behind_queue[workflow_id] = state

            return redis_success

        except Exception as e:
            logger.error(f"Write-behind failed for workflow {workflow_id}: {e}")
            return False

    async def _cache_aside_write(self,
                               workflow_id: str,
                               state: WorkflowState,
                               metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Cache-aside strategy: write to PostgreSQL, optionally update cache."""
        try:
            # Write to PostgreSQL first
            postgres_success = await self.postgres_store.store_state(workflow_id, state, metadata)

            if postgres_success:
                # Optionally update cache
                await self._update_cache(workflow_id, state)

            return postgres_success

        except Exception as e:
            logger.error(f"Cache-aside write failed for workflow {workflow_id}: {e}")
            return False

    async def _refresh_ahead_write(self,
                                 workflow_id: str,
                                 state: WorkflowState,
                                 metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Refresh-ahead strategy: similar to cache-aside with proactive refresh."""
        # For writes, same as cache-aside
        return await self._cache_aside_write(workflow_id, state, metadata)

    async def _update_cache(self, workflow_id: str, state: WorkflowState) -> bool:
        """Update cache with new state."""
        try:
            return await self.redis_store.store_state(workflow_id, state, self.cache_ttl)
        except Exception as e:
            logger.warning(f"Failed to update cache for workflow {workflow_id}: {e}")
            return False

    async def _failover_retrieve(self, workflow_id: str) -> Optional[WorkflowState]:
        """Failover retrieval when primary method fails."""
        try:
            # Try the other store as failover
            return await self.postgres_store.retrieve_state(workflow_id)
        except Exception as e:
            logger.error(f"Failover retrieval failed for workflow {workflow_id}: {e}")
            return None

    async def _write_behind_loop(self) -> None:
        """Background task to process write-behind queue."""
        while self._running:
            try:
                if self.write_behind_queue:
                    # Copy and clear queue
                    current_queue = dict(self.write_behind_queue)
                    self.write_behind_queue.clear()

                    # Write to PostgreSQL
                    tasks = []
                    for workflow_id, state in current_queue.items():
                        task = asyncio.create_task(
                            self.postgres_store.store_state(workflow_id, state)
                        )
                        tasks.append((workflow_id, task))

                    # Wait for all writes
                    for workflow_id, task in tasks:
                        try:
                            success = await task
                            if not success:
                                logger.warning(f"Write-behind failed for workflow {workflow_id}")
                        except Exception as e:
                            logger.error(f"Write-behind error for workflow {workflow_id}: {e}")

                await asyncio.sleep(self.write_behind_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in write-behind loop: {e}")
                await asyncio.sleep(self.write_behind_interval)

    async def _flush_write_behind_queue(self) -> None:
        """Flush remaining items in write-behind queue."""
        if not self.write_behind_queue:
            return

        try:
            logger.info(f"Flushing {len(self.write_behind_queue)} items from write-behind queue")

            for workflow_id, state in self.write_behind_queue.items():
                try:
                    await self.postgres_store.store_state(workflow_id, state)
                except Exception as e:
                    logger.error(f"Failed to flush workflow {workflow_id}: {e}")

            self.write_behind_queue.clear()

        except Exception as e:
            logger.error(f"Error flushing write-behind queue: {e}")

    async def _warm_up_cache(self) -> None:
        """Warm up cache with recent workflow states."""
        try:
            logger.info("Warming up cache...")

            # Get recent workflows from PostgreSQL
            recent_workflows = await self.postgres_store.list_workflows(
                limit=1000,  # Warm up with 1000 most recent
                sort_by="updated_at",
                sort_order="DESC"
            )

            # Load states into cache
            warmup_count = 0
            for workflow_info in recent_workflows:
                try:
                    workflow_id = workflow_info['workflow_id']
                    state = await self.postgres_store.retrieve_state(workflow_id)

                    if state:
                        await self._update_cache(workflow_id, state)
                        warmup_count += 1

                except Exception as e:
                    logger.warning(f"Failed to warm up cache for workflow {workflow_id}: {e}")

            logger.info(f"Cache warmed up with {warmup_count} workflow states")

        except Exception as e:
            logger.error(f"Cache warmup failed: {e}")

    async def force_sync(self) -> Dict[str, int]:
        """Force synchronization between Redis and PostgreSQL."""
        try:
            # Get all workflows from Redis
            redis_workflows = await self.redis_store.list_workflows(limit=10000)

            synced_count = 0
            error_count = 0

            for workflow_info in redis_workflows:
                try:
                    workflow_id = workflow_info['workflow_id']

                    # Get state from Redis
                    redis_state = await self.redis_store.retrieve_state(workflow_id)
                    if not redis_state:
                        continue

                    # Get state from PostgreSQL
                    postgres_state = await self.postgres_store.retrieve_state(workflow_id)

                    # Sync if different or missing
                    if not postgres_state or postgres_state.version < redis_state.version:
                        success = await self.postgres_store.store_state(workflow_id, redis_state)
                        if success:
                            synced_count += 1
                        else:
                            error_count += 1

                except Exception as e:
                    logger.warning(f"Failed to sync workflow {workflow_id}: {e}")
                    error_count += 1

            return {
                'synced_count': synced_count,
                'error_count': error_count,
                'total_checked': len(redis_workflows)
            }

        except Exception as e:
            logger.error(f"Force sync failed: {e}")
            return {'synced_count': 0, 'error_count': 0, 'total_checked': 0}