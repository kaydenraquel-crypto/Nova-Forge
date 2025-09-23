"""
Redis-based state store for Nova Forge workflow state management.

Provides high-performance, in-memory state storage with persistence,
clustering support, and advanced Redis features.
"""

from typing import Dict, List, Optional, Any, Set
import asyncio
import json
import logging
from datetime import datetime, timedelta
import redis.asyncio as redis
from redis.asyncio import Redis

from ..state_machine import WorkflowState
from ..state_serializer import StateSerializer, SerializationFormat

logger = logging.getLogger(__name__)


class RedisStateStore:
    """
    Redis-based state store with advanced features.

    Provides distributed state storage using Redis with support for
    clustering, transactions, and pub/sub for state change notifications.
    """

    def __init__(self,
                 redis_url: str = "redis://localhost:6379",
                 key_prefix: str = "nova_forge:state:",
                 default_ttl: Optional[int] = None,
                 enable_clustering: bool = False,
                 enable_notifications: bool = True):
        self.redis_url = redis_url
        self.key_prefix = key_prefix
        self.default_ttl = default_ttl  # TTL in seconds
        self.enable_clustering = enable_clustering
        self.enable_notifications = enable_notifications

        self.redis_client: Optional[Redis] = None
        self.serializer = StateSerializer(SerializationFormat.MSGPACK)
        self._notification_handlers: List[callable] = []

    async def connect(self) -> None:
        """Connect to Redis."""
        try:
            if self.enable_clustering:
                from redis.asyncio.cluster import RedisCluster
                self.redis_client = RedisCluster.from_url(self.redis_url)
            else:
                self.redis_client = redis.from_url(self.redis_url)

            # Test connection
            await self.redis_client.ping()

            # Setup notifications if enabled
            if self.enable_notifications:
                await self._setup_notifications()

            logger.info("Connected to Redis state store")

        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def disconnect(self) -> None:
        """Disconnect from Redis."""
        if self.redis_client:
            await self.redis_client.close()
            self.redis_client = None
            logger.info("Disconnected from Redis state store")

    async def store_state(self,
                         workflow_id: str,
                         state: WorkflowState,
                         ttl: Optional[int] = None) -> bool:
        """
        Store workflow state in Redis.

        Args:
            workflow_id: Workflow identifier
            state: WorkflowState to store
            ttl: Time-to-live in seconds (optional)

        Returns:
            Success status
        """
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            # Serialize state
            serialization_result = self.serializer.serialize(state)

            # Create Redis key
            key = f"{self.key_prefix}{workflow_id}"

            # Store state with optional TTL
            ttl_value = ttl or self.default_ttl
            if ttl_value:
                await self.redis_client.setex(key, ttl_value, serialization_result.data)
            else:
                await self.redis_client.set(key, serialization_result.data)

            # Store metadata separately for querying
            metadata_key = f"{self.key_prefix}metadata:{workflow_id}"
            metadata = {
                'workflow_id': workflow_id,
                'state_type': state.state_type.value,
                'version': state.version,
                'updated_at': state.updated_at.isoformat(),
                'created_at': state.created_at.isoformat(),
                'data_size': serialization_result.compressed_size
            }

            await self.redis_client.hset(metadata_key, mapping=metadata)
            if ttl_value:
                await self.redis_client.expire(metadata_key, ttl_value)

            # Publish state change notification
            if self.enable_notifications:
                await self._publish_state_change(workflow_id, state)

            logger.debug(f"Stored state for workflow {workflow_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to store state for workflow {workflow_id}: {e}")
            return False

    async def retrieve_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """
        Retrieve workflow state from Redis.

        Args:
            workflow_id: Workflow identifier

        Returns:
            WorkflowState or None if not found
        """
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            # Get serialized state
            key = f"{self.key_prefix}{workflow_id}"
            serialized_data = await self.redis_client.get(key)

            if not serialized_data:
                return None

            # Deserialize state
            state = self.serializer.deserialize(serialized_data)

            logger.debug(f"Retrieved state for workflow {workflow_id}")
            return state

        except Exception as e:
            logger.error(f"Failed to retrieve state for workflow {workflow_id}: {e}")
            return None

    async def delete_state(self, workflow_id: str) -> bool:
        """
        Delete workflow state from Redis.

        Args:
            workflow_id: Workflow identifier

        Returns:
            Success status
        """
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            # Delete state and metadata
            state_key = f"{self.key_prefix}{workflow_id}"
            metadata_key = f"{self.key_prefix}metadata:{workflow_id}"

            async with self.redis_client.pipeline() as pipe:
                pipe.delete(state_key)
                pipe.delete(metadata_key)
                results = await pipe.execute()

            deleted_count = sum(results)

            # Publish deletion notification
            if self.enable_notifications and deleted_count > 0:
                await self._publish_state_deletion(workflow_id)

            logger.debug(f"Deleted state for workflow {workflow_id}")
            return deleted_count > 0

        except Exception as e:
            logger.error(f"Failed to delete state for workflow {workflow_id}: {e}")
            return False

    async def list_workflows(self,
                           state_type_filter: Optional[str] = None,
                           limit: int = 100,
                           offset: int = 0) -> List[Dict[str, Any]]:
        """
        List workflows with optional filtering.

        Args:
            state_type_filter: Filter by state type
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of workflow metadata
        """
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            # Get all metadata keys
            pattern = f"{self.key_prefix}metadata:*"
            metadata_keys = []

            # Use scan for better performance with large datasets
            async for key in self.redis_client.scan_iter(match=pattern, count=1000):
                metadata_keys.append(key)

            # Apply pagination
            start_idx = offset
            end_idx = offset + limit
            paginated_keys = metadata_keys[start_idx:end_idx]

            # Retrieve metadata for paginated keys
            workflows = []
            for key in paginated_keys:
                metadata = await self.redis_client.hgetall(key)
                if metadata:
                    # Convert bytes to strings
                    metadata = {k.decode() if isinstance(k, bytes) else k:
                              v.decode() if isinstance(v, bytes) else v
                              for k, v in metadata.items()}

                    # Apply state type filter
                    if state_type_filter and metadata.get('state_type') != state_type_filter:
                        continue

                    workflows.append(metadata)

            return workflows

        except Exception as e:
            logger.error(f"Failed to list workflows: {e}")
            return []

    async def update_state_atomic(self,
                                 workflow_id: str,
                                 update_function: callable,
                                 max_retries: int = 3) -> Optional[WorkflowState]:
        """
        Atomically update workflow state using optimistic locking.

        Args:
            workflow_id: Workflow identifier
            update_function: Function to update the state
            max_retries: Maximum retry attempts

        Returns:
            Updated WorkflowState or None if failed
        """
        for attempt in range(max_retries):
            try:
                if not self.redis_client:
                    raise RuntimeError("Redis client not connected")

                key = f"{self.key_prefix}{workflow_id}"

                # Start watching the key for changes
                async with self.redis_client.pipeline() as pipe:
                    await pipe.watch(key)

                    # Get current state
                    current_data = await self.redis_client.get(key)
                    if not current_data:
                        return None

                    current_state = self.serializer.deserialize(current_data)

                    # Apply update function
                    updated_state = update_function(current_state)
                    if not updated_state:
                        await pipe.unwatch()
                        return None

                    # Serialize updated state
                    serialization_result = self.serializer.serialize(updated_state)

                    # Execute transaction
                    pipe.multi()
                    pipe.set(key, serialization_result.data)

                    # Update metadata
                    metadata_key = f"{self.key_prefix}metadata:{workflow_id}"
                    metadata = {
                        'version': updated_state.version,
                        'updated_at': updated_state.updated_at.isoformat(),
                        'state_type': updated_state.state_type.value
                    }
                    pipe.hset(metadata_key, mapping=metadata)

                    # Execute pipeline
                    await pipe.execute()

                    # Publish notification
                    if self.enable_notifications:
                        await self._publish_state_change(workflow_id, updated_state)

                    logger.debug(f"Atomically updated state for workflow {workflow_id}")
                    return updated_state

            except redis.WatchError:
                # Retry on watch error (optimistic lock failure)
                logger.debug(f"Optimistic lock failed for workflow {workflow_id}, attempt {attempt + 1}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(0.1 * (attempt + 1))  # Exponential backoff
                continue

            except Exception as e:
                logger.error(f"Failed to atomically update state for workflow {workflow_id}: {e}")
                return None

        logger.warning(f"Failed to atomically update state for workflow {workflow_id} after {max_retries} attempts")
        return None

    async def bulk_store_states(self, states: Dict[str, WorkflowState]) -> Dict[str, bool]:
        """
        Store multiple workflow states in a single operation.

        Args:
            states: Dictionary mapping workflow_id to WorkflowState

        Returns:
            Dictionary mapping workflow_id to success status
        """
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            results = {}

            # Use pipeline for batch operations
            async with self.redis_client.pipeline() as pipe:
                for workflow_id, state in states.items():
                    try:
                        # Serialize state
                        serialization_result = self.serializer.serialize(state)

                        # Add to pipeline
                        key = f"{self.key_prefix}{workflow_id}"
                        pipe.set(key, serialization_result.data)

                        # Add metadata
                        metadata_key = f"{self.key_prefix}metadata:{workflow_id}"
                        metadata = {
                            'workflow_id': workflow_id,
                            'state_type': state.state_type.value,
                            'version': state.version,
                            'updated_at': state.updated_at.isoformat()
                        }
                        pipe.hset(metadata_key, mapping=metadata)

                        results[workflow_id] = True

                    except Exception as e:
                        logger.warning(f"Failed to prepare bulk store for workflow {workflow_id}: {e}")
                        results[workflow_id] = False

                # Execute pipeline
                await pipe.execute()

            logger.info(f"Bulk stored {len(states)} workflow states")
            return results

        except Exception as e:
            logger.error(f"Failed to bulk store states: {e}")
            return {workflow_id: False for workflow_id in states.keys()}

    async def get_state_statistics(self) -> Dict[str, Any]:
        """Get statistics about stored states."""
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            # Count total states
            state_pattern = f"{self.key_prefix}*"
            state_keys = []
            async for key in self.redis_client.scan_iter(match=state_pattern, count=1000):
                if not key.decode().endswith(':metadata'):
                    state_keys.append(key)

            total_states = len(state_keys)

            # Count by state type
            metadata_pattern = f"{self.key_prefix}metadata:*"
            state_type_counts = {}
            total_size = 0

            async for key in self.redis_client.scan_iter(match=metadata_pattern, count=1000):
                metadata = await self.redis_client.hgetall(key)
                if metadata:
                    state_type = metadata.get(b'state_type', b'unknown').decode()
                    state_type_counts[state_type] = state_type_counts.get(state_type, 0) + 1

                    # Add to total size
                    data_size = metadata.get(b'data_size', b'0')
                    try:
                        total_size += int(data_size)
                    except (ValueError, TypeError):
                        pass

            return {
                'total_states': total_states,
                'state_type_distribution': state_type_counts,
                'total_storage_bytes': total_size,
                'average_state_size': total_size / total_states if total_states > 0 else 0,
                'redis_info': await self._get_redis_info()
            }

        except Exception as e:
            logger.error(f"Failed to get state statistics: {e}")
            return {}

    async def cleanup_expired_states(self) -> int:
        """Clean up expired states and return count of cleaned items."""
        try:
            if not self.redis_client:
                raise RuntimeError("Redis client not connected")

            # Redis automatically handles TTL expiration
            # This method can be used for custom cleanup logic
            cleaned_count = 0

            # Get all state keys
            pattern = f"{self.key_prefix}*"
            keys_to_check = []

            async for key in self.redis_client.scan_iter(match=pattern, count=1000):
                keys_to_check.append(key)

            # Check for orphaned metadata (state deleted but metadata remains)
            for key in keys_to_check:
                key_str = key.decode() if isinstance(key, bytes) else key

                if 'metadata:' in key_str:
                    # Extract workflow_id from metadata key
                    workflow_id = key_str.split('metadata:')[-1]
                    state_key = f"{self.key_prefix}{workflow_id}"

                    # Check if corresponding state exists
                    state_exists = await self.redis_client.exists(state_key)
                    if not state_exists:
                        # Delete orphaned metadata
                        await self.redis_client.delete(key)
                        cleaned_count += 1

            if cleaned_count > 0:
                logger.info(f"Cleaned up {cleaned_count} orphaned metadata entries")

            return cleaned_count

        except Exception as e:
            logger.error(f"Failed to cleanup expired states: {e}")
            return 0

    async def add_notification_handler(self, handler: callable) -> None:
        """Add a handler for state change notifications."""
        self._notification_handlers.append(handler)

    async def _setup_notifications(self) -> None:
        """Setup Redis pub/sub for state change notifications."""
        # This would setup Redis pub/sub channels for real-time notifications
        # Implementation would depend on specific requirements
        pass

    async def _publish_state_change(self, workflow_id: str, state: WorkflowState) -> None:
        """Publish state change notification."""
        if not self.enable_notifications:
            return

        try:
            channel = f"nova_forge:state_changes"
            message = {
                'workflow_id': workflow_id,
                'state_type': state.state_type.value,
                'version': state.version,
                'timestamp': datetime.now().isoformat()
            }

            await self.redis_client.publish(channel, json.dumps(message))

        except Exception as e:
            logger.warning(f"Failed to publish state change notification: {e}")

    async def _publish_state_deletion(self, workflow_id: str) -> None:
        """Publish state deletion notification."""
        if not self.enable_notifications:
            return

        try:
            channel = f"nova_forge:state_deletions"
            message = {
                'workflow_id': workflow_id,
                'timestamp': datetime.now().isoformat()
            }

            await self.redis_client.publish(channel, json.dumps(message))

        except Exception as e:
            logger.warning(f"Failed to publish state deletion notification: {e}")

    async def _get_redis_info(self) -> Dict[str, Any]:
        """Get Redis server information."""
        try:
            info = await self.redis_client.info()
            return {
                'redis_version': info.get('redis_version'),
                'used_memory': info.get('used_memory'),
                'connected_clients': info.get('connected_clients'),
                'total_commands_processed': info.get('total_commands_processed'),
                'keyspace_hits': info.get('keyspace_hits'),
                'keyspace_misses': info.get('keyspace_misses')
            }
        except Exception as e:
            logger.warning(f"Failed to get Redis info: {e}")
            return {}