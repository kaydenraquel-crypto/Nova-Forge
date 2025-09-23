"""Test execution queue implementation using Redis."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Dict, List, Optional

from redis import Redis
from redis.exceptions import RedisError

from .schemas import TestQueueStatus

logger = logging.getLogger(__name__)


class TestExecutionQueue:
    """Redis-based test execution queue."""

    def __init__(self, redis_client: Optional[Redis] = None, queue_name: str = "nova_forge:test_queue"):
        self.redis = redis_client
        self.queue_name = queue_name
        self.processing_set = f"{queue_name}:processing"
        self.failed_set = f"{queue_name}:failed"
        self.completed_set = f"{queue_name}:completed"
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None

    async def enqueue(self, execution_id: str, priority: int = 0) -> bool:
        """Add a test execution to the queue."""
        if not self.redis:
            logger.warning("Redis not available, cannot enqueue test execution")
            return False

        try:
            # Add to priority queue (lower priority number = higher priority)
            result = self.redis.zadd(self.queue_name, {execution_id: priority})
            logger.info(f"Enqueued test execution {execution_id} with priority {priority}")
            return result > 0
        except RedisError as e:
            logger.error(f"Failed to enqueue test execution {execution_id}: {e}")
            return False

    async def dequeue(self, timeout: int = 10) -> Optional[str]:
        """Remove and return the next test execution from the queue."""
        if not self.redis:
            return None

        try:
            # Get the highest priority item (lowest score)
            result = self.redis.bzpopmin(self.queue_name, timeout=timeout)
            if result:
                queue_name, execution_id, priority = result
                execution_id = execution_id.decode('utf-8')

                # Move to processing set
                self.redis.sadd(self.processing_set, execution_id)
                logger.info(f"Dequeued test execution {execution_id} for processing")
                return execution_id
        except RedisError as e:
            logger.error(f"Failed to dequeue test execution: {e}")

        return None

    async def remove(self, execution_id: str) -> bool:
        """Remove a test execution from the queue."""
        if not self.redis:
            return False

        try:
            # Remove from queue and processing set
            removed_from_queue = self.redis.zrem(self.queue_name, execution_id)
            removed_from_processing = self.redis.srem(self.processing_set, execution_id)

            success = removed_from_queue > 0 or removed_from_processing > 0
            if success:
                logger.info(f"Removed test execution {execution_id} from queue")

            return success
        except RedisError as e:
            logger.error(f"Failed to remove test execution {execution_id}: {e}")
            return False

    async def mark_completed(self, execution_id: str) -> bool:
        """Mark a test execution as completed."""
        if not self.redis:
            return False

        try:
            # Move from processing to completed
            pipe = self.redis.pipeline()
            pipe.srem(self.processing_set, execution_id)
            pipe.sadd(self.completed_set, execution_id)
            # Keep completed executions for 7 days
            pipe.expire(self.completed_set, 7 * 24 * 3600)
            pipe.execute()

            logger.info(f"Marked test execution {execution_id} as completed")
            return True
        except RedisError as e:
            logger.error(f"Failed to mark test execution {execution_id} as completed: {e}")
            return False

    async def mark_failed(self, execution_id: str, error: Optional[str] = None) -> bool:
        """Mark a test execution as failed."""
        if not self.redis:
            return False

        try:
            # Move from processing to failed
            pipe = self.redis.pipeline()
            pipe.srem(self.processing_set, execution_id)

            # Store error information if provided
            if error:
                failure_info = {
                    "execution_id": execution_id,
                    "error": error,
                    "timestamp": asyncio.get_event_loop().time()
                }
                pipe.hset(self.failed_set, execution_id, json.dumps(failure_info))
            else:
                pipe.sadd(self.failed_set, execution_id)

            # Keep failed executions for 30 days
            pipe.expire(self.failed_set, 30 * 24 * 3600)
            pipe.execute()

            logger.error(f"Marked test execution {execution_id} as failed: {error}")
            return True
        except RedisError as e:
            logger.error(f"Failed to mark test execution {execution_id} as failed: {e}")
            return False

    async def get_status(self) -> TestQueueStatus:
        """Get current queue status."""
        if not self.redis:
            return TestQueueStatus(
                pending_count=0,
                running_count=0,
                completed_count=0,
                failed_count=0,
                queue_depth=0,
                estimated_wait_time_seconds=None,
            )

        try:
            # Get counts for different states
            pending_count = self.redis.zcard(self.queue_name)
            running_count = self.redis.scard(self.processing_set)
            completed_count = self.redis.scard(self.completed_set)
            failed_count = self.redis.scard(self.failed_set)

            # Estimate wait time based on queue depth and average processing time
            queue_depth = pending_count
            # Simple estimation: assume 5 minutes per test execution
            estimated_wait_time = queue_depth * 300 if queue_depth > 0 else None

            return TestQueueStatus(
                pending_count=pending_count,
                running_count=running_count,
                completed_count=completed_count,
                failed_count=failed_count,
                queue_depth=queue_depth,
                estimated_wait_time_seconds=estimated_wait_time,
            )
        except RedisError as e:
            logger.error(f"Failed to get queue status: {e}")
            return TestQueueStatus(
                pending_count=0,
                running_count=0,
                completed_count=0,
                failed_count=0,
                queue_depth=0,
                estimated_wait_time_seconds=None,
            )

    async def get_pending_executions(self, limit: int = 100) -> List[str]:
        """Get list of pending executions."""
        if not self.redis:
            return []

        try:
            # Get executions from queue (sorted by priority)
            result = self.redis.zrange(self.queue_name, 0, limit - 1)
            return [execution_id.decode('utf-8') for execution_id in result]
        except RedisError as e:
            logger.error(f"Failed to get pending executions: {e}")
            return []

    async def get_processing_executions(self) -> List[str]:
        """Get list of currently processing executions."""
        if not self.redis:
            return []

        try:
            result = self.redis.smembers(self.processing_set)
            return [execution_id.decode('utf-8') for execution_id in result]
        except RedisError as e:
            logger.error(f"Failed to get processing executions: {e}")
            return []

    async def get_failed_executions(self, limit: int = 100) -> Dict[str, Optional[str]]:
        """Get list of failed executions with error information."""
        if not self.redis:
            return {}

        try:
            # Check if failed_set is a hash (with error info) or a set
            if self.redis.type(self.failed_set) == b'hash':
                result = self.redis.hgetall(self.failed_set)
                failed_executions = {}
                for execution_id_bytes, error_info_bytes in result.items():
                    execution_id = execution_id_bytes.decode('utf-8')
                    try:
                        error_info = json.loads(error_info_bytes.decode('utf-8'))
                        failed_executions[execution_id] = error_info.get('error')
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        failed_executions[execution_id] = None
                return failed_executions
            else:
                # Simple set without error information
                result = self.redis.smembers(self.failed_set)
                return {execution_id.decode('utf-8'): None for execution_id in result}
        except RedisError as e:
            logger.error(f"Failed to get failed executions: {e}")
            return {}

    async def clear_completed(self, older_than_seconds: int = 24 * 3600) -> int:
        """Clear completed executions older than specified time."""
        if not self.redis:
            return 0

        try:
            # For simplicity, just clear all completed executions
            # In a real implementation, you'd want to track timestamps
            cleared = self.redis.delete(self.completed_set)
            logger.info(f"Cleared {cleared} completed executions")
            return cleared
        except RedisError as e:
            logger.error(f"Failed to clear completed executions: {e}")
            return 0

    async def clear_failed(self, older_than_seconds: int = 7 * 24 * 3600) -> int:
        """Clear failed executions older than specified time."""
        if not self.redis:
            return 0

        try:
            # For simplicity, just clear all failed executions
            # In a real implementation, you'd want to track timestamps
            cleared = self.redis.delete(self.failed_set)
            logger.info(f"Cleared {cleared} failed executions")
            return cleared
        except RedisError as e:
            logger.error(f"Failed to clear failed executions: {e}")
            return 0

    def start_worker(self, max_concurrent: int = 5) -> None:
        """Start the queue worker task."""
        if self._running:
            logger.warning("Queue worker is already running")
            return

        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop(max_concurrent))
        logger.info(f"Started test queue worker with max {max_concurrent} concurrent executions")

    def stop_worker(self) -> None:
        """Stop the queue worker task."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            self._worker_task = None
        logger.info("Stopped test queue worker")

    async def _worker_loop(self, max_concurrent: int) -> None:
        """Main worker loop for processing test executions."""
        from .executor import TestExecutor

        executor = TestExecutor()
        running_tasks: List[asyncio.Task] = []

        while self._running:
            try:
                # Clean up completed tasks
                running_tasks = [task for task in running_tasks if not task.done()]

                # Start new tasks if we have capacity
                while len(running_tasks) < max_concurrent and self._running:
                    execution_id = await self.dequeue(timeout=5)
                    if not execution_id:
                        break

                    # Start execution task
                    task = asyncio.create_task(self._execute_test(executor, execution_id))
                    running_tasks.append(task)

                # Wait a bit before checking again
                await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"Error in queue worker loop: {e}")
                await asyncio.sleep(5)

        # Wait for running tasks to complete
        if running_tasks:
            await asyncio.gather(*running_tasks, return_exceptions=True)

    async def _execute_test(self, executor: TestExecutor, execution_id: str) -> None:
        """Execute a single test and update its status."""
        try:
            logger.info(f"Starting test execution {execution_id}")
            await executor.execute(execution_id)
            await self.mark_completed(execution_id)
            logger.info(f"Completed test execution {execution_id}")
        except Exception as e:
            error_msg = f"Test execution failed: {e}"
            logger.error(f"Failed test execution {execution_id}: {error_msg}")
            await self.mark_failed(execution_id, error_msg)