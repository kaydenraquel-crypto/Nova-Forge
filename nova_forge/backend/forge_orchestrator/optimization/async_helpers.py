"""Async optimization helpers for Nova Forge.

This module provides utilities for optimizing async operations,
batch processing, and concurrent execution patterns.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, TypeVar, Union
from collections import defaultdict
import time

T = TypeVar('T')
R = TypeVar('R')


@dataclass
class BatchConfig:
    """Configuration for batch processing."""

    batch_size: int = 100
    max_wait_time_ms: int = 1000
    max_concurrent_batches: int = 5
    retry_attempts: int = 3
    retry_delay_ms: int = 100


@dataclass
class BatchResult:
    """Result of batch processing."""

    total_items: int
    successful_items: int
    failed_items: int
    batch_count: int
    total_time_ms: float
    errors: List[str] = field(default_factory=list)


class BatchProcessor:
    """High-performance batch processor for async operations."""

    def __init__(
        self,
        config: BatchConfig,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize batch processor."""
        self.config = config
        self.logger = logger or logging.getLogger("nova_forge.batch_processor")

        self._pending_items: List[Any] = []
        self._batch_queue: asyncio.Queue = asyncio.Queue()
        self._results: List[Any] = []
        self._processing = False

    async def process_items(
        self,
        items: List[T],
        processor_func: Callable[[List[T]], Awaitable[List[R]]]
    ) -> BatchResult:
        """Process items in batches."""
        start_time = time.perf_counter()
        total_items = len(items)
        successful_items = 0
        failed_items = 0
        errors = []

        # Split items into batches
        batches = [
            items[i:i + self.config.batch_size]
            for i in range(0, len(items), self.config.batch_size)
        ]

        # Process batches with concurrency limit
        semaphore = asyncio.Semaphore(self.config.max_concurrent_batches)
        tasks = [
            self._process_batch_with_semaphore(batch, processor_func, semaphore)
            for batch in batches
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Analyze results
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                failed_items += len(batches[i])
                errors.append(f"Batch {i + 1}: {str(result)}")
            else:
                successful_items += len(result) if result else 0

        total_time = (time.perf_counter() - start_time) * 1000

        return BatchResult(
            total_items=total_items,
            successful_items=successful_items,
            failed_items=failed_items,
            batch_count=len(batches),
            total_time_ms=total_time,
            errors=errors
        )

    async def _process_batch_with_semaphore(
        self,
        batch: List[T],
        processor_func: Callable[[List[T]], Awaitable[List[R]]],
        semaphore: asyncio.Semaphore
    ) -> List[R]:
        """Process a single batch with semaphore control."""
        async with semaphore:
            for attempt in range(self.config.retry_attempts):
                try:
                    return await processor_func(batch)
                except Exception as e:
                    if attempt == self.config.retry_attempts - 1:
                        raise
                    await asyncio.sleep(self.config.retry_delay_ms / 1000)
                    self.logger.warning(
                        "Batch processing attempt %d failed: %s",
                        attempt + 1, e
                    )

        return []


class AsyncHelpers:
    """Collection of async optimization utilities."""

    @staticmethod
    async def gather_with_limit(
        *coroutines: Awaitable[T],
        limit: int = 10,
        return_exceptions: bool = False
    ) -> List[Union[T, Exception]]:
        """Execute coroutines with concurrency limit."""
        semaphore = asyncio.Semaphore(limit)

        async def sem_coro(coro):
            async with semaphore:
                return await coro

        limited_coroutines = [sem_coro(coro) for coro in coroutines]
        return await asyncio.gather(*limited_coroutines, return_exceptions=return_exceptions)

    @staticmethod
    async def timeout_gather(
        *coroutines: Awaitable[T],
        timeout_seconds: float,
        return_partial: bool = True
    ) -> List[Optional[T]]:
        """Execute coroutines with timeout, optionally returning partial results."""
        try:
            return await asyncio.wait_for(
                asyncio.gather(*coroutines, return_exceptions=True),
                timeout=timeout_seconds
            )
        except asyncio.TimeoutError:
            if return_partial:
                # Return results from completed coroutines
                done, pending = await asyncio.wait(
                    list(coroutines),
                    timeout=0,
                    return_when=asyncio.ALL_COMPLETED
                )

                results = []
                for task in done:
                    try:
                        results.append(await task)
                    except Exception:
                        results.append(None)

                # Cancel pending tasks
                for task in pending:
                    task.cancel()

                return results
            else:
                raise

    @staticmethod
    async def retry_async(
        coro_func: Callable[[], Awaitable[T]],
        max_attempts: int = 3,
        delay_seconds: float = 1.0,
        backoff_factor: float = 2.0,
        exceptions: tuple = (Exception,)
    ) -> T:
        """Retry async function with exponential backoff."""
        last_exception = None
        current_delay = delay_seconds

        for attempt in range(max_attempts):
            try:
                return await coro_func()
            except exceptions as e:
                last_exception = e
                if attempt == max_attempts - 1:
                    break

                await asyncio.sleep(current_delay)
                current_delay *= backoff_factor

        raise last_exception

    @staticmethod
    async def rate_limited_execution(
        coroutines: List[Awaitable[T]],
        rate_per_second: float,
        burst_size: int = 1
    ) -> List[T]:
        """Execute coroutines with rate limiting."""
        if not coroutines:
            return []

        results = []
        interval = 1.0 / rate_per_second
        burst_interval = interval / burst_size

        for i in range(0, len(coroutines), burst_size):
            # Execute burst
            burst = coroutines[i:i + burst_size]
            burst_results = await asyncio.gather(*burst, return_exceptions=True)
            results.extend(burst_results)

            # Wait for next burst (except for last batch)
            if i + burst_size < len(coroutines):
                await asyncio.sleep(burst_interval)

        return results

    @staticmethod
    async def stream_processor(
        async_generator: Any,
        processor_func: Callable[[T], Awaitable[R]],
        buffer_size: int = 100,
        max_concurrent: int = 10
    ) -> List[R]:
        """Process async stream with buffering and concurrency control."""
        results = []
        buffer = []
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_with_semaphore(item):
            async with semaphore:
                return await processor_func(item)

        async for item in async_generator:
            buffer.append(item)

            if len(buffer) >= buffer_size:
                # Process buffer
                tasks = [process_with_semaphore(item) for item in buffer]
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                results.extend([r for r in batch_results if not isinstance(r, Exception)])
                buffer.clear()

        # Process remaining items in buffer
        if buffer:
            tasks = [process_with_semaphore(item) for item in buffer]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            results.extend([r for r in batch_results if not isinstance(r, Exception)])

        return results

    @staticmethod
    def create_task_pool(max_size: int = 100) -> Dict[str, Any]:
        """Create a managed task pool for long-running operations."""
        return {
            'tasks': {},
            'max_size': max_size,
            'completed': [],
            'failed': []
        }

    @staticmethod
    async def submit_to_pool(
        pool: Dict[str, Any],
        task_id: str,
        coro: Awaitable[T]
    ) -> bool:
        """Submit task to pool with size limit."""
        if len(pool['tasks']) >= pool['max_size']:
            return False

        async def managed_task():
            try:
                result = await coro
                pool['completed'].append((task_id, result))
                return result
            except Exception as e:
                pool['failed'].append((task_id, e))
                raise
            finally:
                pool['tasks'].pop(task_id, None)

        task = asyncio.create_task(managed_task())
        pool['tasks'][task_id] = task
        return True

    @staticmethod
    async def wait_for_pool(
        pool: Dict[str, Any],
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """Wait for all tasks in pool to complete."""
        if not pool['tasks']:
            return {
                'completed': pool['completed'],
                'failed': pool['failed'],
                'pending': []
            }

        try:
            await asyncio.wait_for(
                asyncio.gather(*pool['tasks'].values(), return_exceptions=True),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            # Cancel remaining tasks
            for task in pool['tasks'].values():
                if not task.done():
                    task.cancel()

        return {
            'completed': pool['completed'],
            'failed': pool['failed'],
            'pending': list(pool['tasks'].keys())
        }


__all__ = [
    "AsyncHelpers",
    "BatchProcessor",
    "BatchConfig",
    "BatchResult",
]