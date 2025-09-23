"""Cache warming and optimization for Nova Forge."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Awaitable

from ..cache.redis_client import RedisManager


@dataclass
class CacheWarmupConfig:
    """Configuration for cache warming operations."""

    # Cache targets
    cache_keys: List[str] = field(default_factory=list)
    cache_patterns: List[str] = field(default_factory=list)

    # Warming strategy
    warmup_interval_seconds: int = 3600  # 1 hour
    max_concurrent_warmups: int = 10
    warmup_timeout_seconds: int = 30

    # Data sources
    warmup_functions: Dict[str, Callable] = field(default_factory=dict)
    priority_keys: List[str] = field(default_factory=list)

    # Behavior
    skip_if_exists: bool = True
    update_ttl: bool = True
    log_warming_stats: bool = True


class CacheWarmer:
    """Intelligent cache warming system."""

    def __init__(
        self,
        redis_manager: RedisManager,
        config: CacheWarmupConfig,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize cache warmer."""
        self.redis_manager = redis_manager
        self.config = config
        self.logger = logger or logging.getLogger("nova_forge.cache_warmer")

        self._warming_stats = {
            "total_warmed": 0,
            "successful_warmups": 0,
            "failed_warmups": 0,
            "last_warmup": None
        }

    async def start_periodic_warming(self):
        """Start periodic cache warming process."""
        self.logger.info("Starting periodic cache warming every %d seconds", self.config.warmup_interval_seconds)

        while True:
            try:
                await self.warm_all_caches()
                await asyncio.sleep(self.config.warmup_interval_seconds)
            except Exception as e:
                self.logger.error("Cache warming failed: %s", e)
                await asyncio.sleep(60)  # Wait before retrying

    async def warm_all_caches(self):
        """Warm all configured caches."""
        start_time = datetime.now(timezone.utc)
        self.logger.info("Starting cache warming cycle")

        # Prepare warmup tasks
        tasks = []

        # Priority keys first
        for key in self.config.priority_keys:
            if key in self.config.warmup_functions:
                task = self._create_warmup_task(key, priority=True)
                tasks.append(task)

        # Regular cache keys
        for key in self.config.cache_keys:
            if key not in self.config.priority_keys and key in self.config.warmup_functions:
                task = self._create_warmup_task(key, priority=False)
                tasks.append(task)

        # Execute warmup tasks with concurrency limit
        semaphore = asyncio.Semaphore(self.config.max_concurrent_warmups)
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Analyze results
        successful = sum(1 for r in results if r is True)
        failed = sum(1 for r in results if isinstance(r, Exception))

        self._warming_stats["total_warmed"] += len(tasks)
        self._warming_stats["successful_warmups"] += successful
        self._warming_stats["failed_warmups"] += failed
        self._warming_stats["last_warmup"] = start_time

        duration = (datetime.now(timezone.utc) - start_time).total_seconds()

        if self.config.log_warming_stats:
            self.logger.info(
                "Cache warming completed: %d successful, %d failed, %.2fs duration",
                successful, failed, duration
            )

    async def _create_warmup_task(self, cache_key: str, priority: bool = False) -> bool:
        """Create a warmup task for a specific cache key."""
        semaphore = asyncio.Semaphore(self.config.max_concurrent_warmups)

        async with semaphore:
            try:
                return await self._warm_single_cache(cache_key, priority)
            except Exception as e:
                self.logger.error("Failed to warm cache %s: %s", cache_key, e)
                return False

    async def _warm_single_cache(self, cache_key: str, priority: bool = False) -> bool:
        """Warm a single cache entry."""
        client = self.redis_manager.try_get_client()
        if not client:
            return False

        # Check if cache already exists and skip if configured
        if self.config.skip_if_exists:
            if client.exists(cache_key):
                return True

        # Get warmup function
        warmup_func = self.config.warmup_functions.get(cache_key)
        if not warmup_func:
            self.logger.warning("No warmup function for cache key: %s", cache_key)
            return False

        try:
            # Execute warmup function with timeout
            if asyncio.iscoroutinefunction(warmup_func):
                data = await asyncio.wait_for(
                    warmup_func(),
                    timeout=self.config.warmup_timeout_seconds
                )
            else:
                data = await asyncio.wait_for(
                    asyncio.get_event_loop().run_in_executor(None, warmup_func),
                    timeout=self.config.warmup_timeout_seconds
                )

            # Store in cache
            if data is not None:
                # Set with appropriate TTL
                ttl = 3600  # Default 1 hour
                if priority:
                    ttl = 7200  # 2 hours for priority items

                client.setex(cache_key, ttl, str(data))
                self.logger.debug("Warmed cache key: %s", cache_key)
                return True

        except asyncio.TimeoutError:
            self.logger.warning("Cache warming timeout for key: %s", cache_key)
        except Exception as e:
            self.logger.error("Cache warming error for key %s: %s", cache_key, e)

        return False

    async def warm_cache_pattern(self, pattern: str, warmup_func: Callable):
        """Warm caches matching a pattern."""
        client = self.redis_manager.try_get_client()
        if not client:
            return

        # Find keys matching pattern
        matching_keys = client.keys(pattern)

        # Warm each matching key
        tasks = []
        for key in matching_keys:
            key_str = key.decode() if isinstance(key, bytes) else key
            task = self._warm_cache_with_function(key_str, warmup_func)
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _warm_cache_with_function(self, cache_key: str, warmup_func: Callable) -> bool:
        """Warm cache using provided function."""
        try:
            if asyncio.iscoroutinefunction(warmup_func):
                data = await warmup_func(cache_key)
            else:
                data = await asyncio.get_event_loop().run_in_executor(None, warmup_func, cache_key)

            if data is not None:
                client = self.redis_manager.try_get_client()
                if client:
                    client.setex(cache_key, 3600, str(data))
                    return True

        except Exception as e:
            self.logger.error("Failed to warm cache %s: %s", cache_key, e)

        return False

    def get_warming_stats(self) -> Dict[str, Any]:
        """Get cache warming statistics."""
        return self._warming_stats.copy()

    async def invalidate_and_warm(self, cache_key: str) -> bool:
        """Invalidate cache and immediately warm it."""
        client = self.redis_manager.try_get_client()
        if not client:
            return False

        # Invalidate existing cache
        client.delete(cache_key)

        # Warm immediately
        return await self._warm_single_cache(cache_key, priority=True)

    def add_warmup_function(self, cache_key: str, warmup_func: Callable):
        """Add a warmup function for a cache key."""
        self.config.warmup_functions[cache_key] = warmup_func
        if cache_key not in self.config.cache_keys:
            self.config.cache_keys.append(cache_key)

    def remove_warmup_function(self, cache_key: str):
        """Remove a warmup function."""
        self.config.warmup_functions.pop(cache_key, None)
        if cache_key in self.config.cache_keys:
            self.config.cache_keys.remove(cache_key)


__all__ = ["CacheWarmer", "CacheWarmupConfig"]