"""Advanced rate limiting implementation for Nova Forge.

This module provides multiple rate limiting algorithms including Token Bucket,
Sliding Window, Leaky Bucket, and Fixed Window implementations with Redis backend.
"""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from redis import Redis

from ..cache.redis_client import RedisManager


class RateLimitAlgorithm(str, Enum):
    """Supported rate limiting algorithms."""

    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"
    LEAKY_BUCKET = "leaky_bucket"
    FIXED_WINDOW = "fixed_window"


class RateLimitScope(str, Enum):
    """Rate limit scopes for different granularities."""

    GLOBAL = "global"
    USER = "user"
    IP = "ip"
    ENDPOINT = "endpoint"
    API_KEY = "api_key"
    CUSTOM = "custom"


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    # Core settings
    requests_per_window: int = 100
    window_size_seconds: int = 60
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.TOKEN_BUCKET

    # Bucket-specific settings (for token bucket and leaky bucket)
    bucket_capacity: Optional[int] = None
    refill_rate: Optional[float] = None

    # Scope and targeting
    scope: RateLimitScope = RateLimitScope.USER
    key_pattern: str = "rate_limit:{scope}:{identifier}"

    # Behavior settings
    enabled: bool = True
    burst_allowance: int = 0
    grace_period_seconds: int = 0

    # Response settings
    include_headers: bool = True
    custom_error_message: Optional[str] = None
    error_status_code: int = 429

    # Redis settings
    redis_key_ttl: int = 86400  # 24 hours
    redis_key_prefix: str = "nova_forge"

    def __post_init__(self):
        """Set defaults based on algorithm if not specified."""
        if self.bucket_capacity is None:
            self.bucket_capacity = self.requests_per_window

        if self.refill_rate is None:
            self.refill_rate = self.requests_per_window / self.window_size_seconds


class RateLimitExceeded(Exception):
    """Exception raised when rate limit is exceeded."""

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: Optional[int] = None,
        current_usage: Optional[int] = None,
        limit: Optional[int] = None,
    ):
        super().__init__(message)
        self.message = message
        self.retry_after = retry_after
        self.current_usage = current_usage
        self.limit = limit


@dataclass
class RateLimitResult:
    """Result of a rate limit check."""

    allowed: bool
    current_usage: int
    limit: int
    reset_time: datetime
    retry_after: Optional[int] = None
    remaining: Optional[int] = None

    @property
    def remaining_safe(self) -> int:
        """Get remaining requests, ensuring non-negative."""
        if self.remaining is not None:
            return max(0, self.remaining)
        return max(0, self.limit - self.current_usage)


class RateLimiter(ABC):
    """Abstract base class for rate limiting implementations."""

    def __init__(
        self,
        config: RateLimitConfig,
        redis_manager: Optional[RedisManager] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """Initialize rate limiter."""
        self.config = config
        self.redis_manager = redis_manager
        self.logger = logger or logging.getLogger("nova_forge.rate_limit")

    @abstractmethod
    async def check_rate_limit(self, identifier: str) -> RateLimitResult:
        """Check if request is within rate limit."""
        pass

    @abstractmethod
    async def reset_rate_limit(self, identifier: str) -> bool:
        """Reset rate limit for identifier."""
        pass

    def _get_redis_key(self, identifier: str) -> str:
        """Generate Redis key for rate limiting."""
        return self.config.key_pattern.format(
            scope=self.config.scope.value,
            identifier=identifier
        )

    def _get_current_window_start(self) -> int:
        """Get current time window start timestamp."""
        now = int(time.time())
        return now - (now % self.config.window_size_seconds)


class TokenBucketLimiter(RateLimiter):
    """Token bucket rate limiting algorithm.

    Allows burst requests up to bucket capacity, then refills at constant rate.
    Good for APIs that need to handle bursts but maintain average rate.
    """

    async def check_rate_limit(self, identifier: str) -> RateLimitResult:
        """Check rate limit using token bucket algorithm."""
        if not self.redis_manager:
            # Fallback: allow all requests if Redis unavailable
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

        try:
            client = self.redis_manager.get_client()
            key = self._get_redis_key(identifier)
            now = time.time()

            # Use Lua script for atomic operations
            lua_script = """
            local key = KEYS[1]
            local capacity = tonumber(ARGV[1])
            local refill_rate = tonumber(ARGV[2])
            local now = tonumber(ARGV[3])
            local ttl = tonumber(ARGV[4])

            local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
            local tokens = tonumber(bucket[1]) or capacity
            local last_refill = tonumber(bucket[2]) or now

            -- Calculate tokens to add based on time elapsed
            local time_passed = now - last_refill
            local tokens_to_add = time_passed * refill_rate
            tokens = math.min(capacity, tokens + tokens_to_add)

            local allowed = 0
            if tokens >= 1 then
                tokens = tokens - 1
                allowed = 1
            end

            -- Update bucket state
            redis.call('HMSET', key, 'tokens', tokens, 'last_refill', now)
            redis.call('EXPIRE', key, ttl)

            return {allowed, tokens, capacity, now}
            """

            result = client.eval(
                lua_script,
                1,  # Number of keys
                key,
                self.config.bucket_capacity,
                self.config.refill_rate,
                now,
                self.config.redis_key_ttl
            )

            allowed, tokens, capacity, timestamp = result
            current_usage = capacity - int(tokens)

            # Calculate reset time (when bucket will be full)
            time_to_full = (capacity - tokens) / self.config.refill_rate
            reset_time = datetime.fromtimestamp(timestamp + time_to_full, tz=timezone.utc)

            return RateLimitResult(
                allowed=bool(allowed),
                current_usage=current_usage,
                limit=capacity,
                reset_time=reset_time,
                remaining=int(tokens),
                retry_after=1 if not allowed else None
            )

        except Exception as e:
            self.logger.error("Token bucket rate limit check failed: %s", e)
            # Fail open - allow request
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

    async def reset_rate_limit(self, identifier: str) -> bool:
        """Reset token bucket to full capacity."""
        if not self.redis_manager:
            return True

        try:
            client = self.redis_manager.get_client()
            key = self._get_redis_key(identifier)
            client.delete(key)
            return True
        except Exception as e:
            self.logger.error("Failed to reset token bucket: %s", e)
            return False


class SlidingWindowLimiter(RateLimiter):
    """Sliding window rate limiting algorithm.

    Maintains precise count over sliding time window.
    More accurate than fixed window but requires more memory.
    """

    async def check_rate_limit(self, identifier: str) -> RateLimitResult:
        """Check rate limit using sliding window algorithm."""
        if not self.redis_manager:
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

        try:
            client = self.redis_manager.get_client()
            key = self._get_redis_key(identifier)
            now = time.time()
            window_start = now - self.config.window_size_seconds

            # Use Lua script for atomic sliding window operations
            lua_script = """
            local key = KEYS[1]
            local window_start = tonumber(ARGV[1])
            local now = tonumber(ARGV[2])
            local limit = tonumber(ARGV[3])
            local ttl = tonumber(ARGV[4])

            -- Remove old entries outside window
            redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)

            -- Count current requests in window
            local current_count = redis.call('ZCARD', key)

            local allowed = 0
            if current_count < limit then
                -- Add new request timestamp
                redis.call('ZADD', key, now, now .. ':' .. math.random())
                allowed = 1
                current_count = current_count + 1
            end

            -- Set expiration
            redis.call('EXPIRE', key, ttl)

            return {allowed, current_count, limit}
            """

            result = client.eval(
                lua_script,
                1,  # Number of keys
                key,
                window_start,
                now,
                self.config.requests_per_window,
                self.config.redis_key_ttl
            )

            allowed, current_count, limit = result

            # Next reset is at the start of next window
            reset_time = datetime.fromtimestamp(now + self.config.window_size_seconds, tz=timezone.utc)

            return RateLimitResult(
                allowed=bool(allowed),
                current_usage=current_count,
                limit=limit,
                reset_time=reset_time,
                remaining=limit - current_count,
                retry_after=self.config.window_size_seconds if not allowed else None
            )

        except Exception as e:
            self.logger.error("Sliding window rate limit check failed: %s", e)
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

    async def reset_rate_limit(self, identifier: str) -> bool:
        """Reset sliding window by clearing all timestamps."""
        if not self.redis_manager:
            return True

        try:
            client = self.redis_manager.get_client()
            key = self._get_redis_key(identifier)
            client.delete(key)
            return True
        except Exception as e:
            self.logger.error("Failed to reset sliding window: %s", e)
            return False


class LeakyBucketLimiter(RateLimiter):
    """Leaky bucket rate limiting algorithm.

    Smooths out bursts by processing requests at constant rate.
    Good for protecting downstream services from sudden spikes.
    """

    async def check_rate_limit(self, identifier: str) -> RateLimitResult:
        """Check rate limit using leaky bucket algorithm."""
        if not self.redis_manager:
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

        try:
            client = self.redis_manager.get_client()
            key = self._get_redis_key(identifier)
            now = time.time()

            # Use Lua script for atomic leaky bucket operations
            lua_script = """
            local key = KEYS[1]
            local capacity = tonumber(ARGV[1])
            local leak_rate = tonumber(ARGV[2])
            local now = tonumber(ARGV[3])
            local ttl = tonumber(ARGV[4])

            local bucket = redis.call('HMGET', key, 'volume', 'last_leak')
            local volume = tonumber(bucket[1]) or 0
            local last_leak = tonumber(bucket[2]) or now

            -- Calculate volume leaked since last check
            local time_passed = now - last_leak
            local leaked_volume = time_passed * leak_rate
            volume = math.max(0, volume - leaked_volume)

            local allowed = 0
            if volume < capacity then
                volume = volume + 1
                allowed = 1
            end

            -- Update bucket state
            redis.call('HMSET', key, 'volume', volume, 'last_leak', now)
            redis.call('EXPIRE', key, ttl)

            return {allowed, volume, capacity, now}
            """

            result = client.eval(
                lua_script,
                1,  # Number of keys
                key,
                self.config.bucket_capacity,
                self.config.refill_rate,  # Leak rate
                now,
                self.config.redis_key_ttl
            )

            allowed, volume, capacity, timestamp = result

            # Calculate when bucket will have space
            time_to_space = (volume - capacity + 1) / self.config.refill_rate if volume >= capacity else 0
            reset_time = datetime.fromtimestamp(timestamp + time_to_space, tz=timezone.utc)

            return RateLimitResult(
                allowed=bool(allowed),
                current_usage=int(volume),
                limit=capacity,
                reset_time=reset_time,
                remaining=capacity - int(volume),
                retry_after=int(time_to_space) + 1 if not allowed else None
            )

        except Exception as e:
            self.logger.error("Leaky bucket rate limit check failed: %s", e)
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

    async def reset_rate_limit(self, identifier: str) -> bool:
        """Reset leaky bucket by emptying it."""
        if not self.redis_manager:
            return True

        try:
            client = self.redis_manager.get_client()
            key = self._get_redis_key(identifier)
            client.delete(key)
            return True
        except Exception as e:
            self.logger.error("Failed to reset leaky bucket: %s", e)
            return False


class FixedWindowLimiter(RateLimiter):
    """Fixed window rate limiting algorithm.

    Simple counter reset at fixed intervals.
    Memory efficient but can allow bursts at window boundaries.
    """

    async def check_rate_limit(self, identifier: str) -> RateLimitResult:
        """Check rate limit using fixed window algorithm."""
        if not self.redis_manager:
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

        try:
            client = self.redis_manager.get_client()
            window_start = self._get_current_window_start()
            key = f"{self._get_redis_key(identifier)}:{window_start}"

            # Use Lua script for atomic increment and check
            lua_script = """
            local key = KEYS[1]
            local limit = tonumber(ARGV[1])
            local ttl = tonumber(ARGV[2])

            local current = redis.call('GET', key)
            if current == false then
                current = 0
            else
                current = tonumber(current)
            end

            local allowed = 0
            if current < limit then
                current = redis.call('INCR', key)
                redis.call('EXPIRE', key, ttl)
                allowed = 1
            end

            return {allowed, current, limit}
            """

            result = client.eval(
                lua_script,
                1,  # Number of keys
                key,
                self.config.requests_per_window,
                self.config.window_size_seconds
            )

            allowed, current_count, limit = result

            # Reset time is at the end of current window
            reset_time = datetime.fromtimestamp(
                window_start + self.config.window_size_seconds,
                tz=timezone.utc
            )

            return RateLimitResult(
                allowed=bool(allowed),
                current_usage=current_count,
                limit=limit,
                reset_time=reset_time,
                remaining=limit - current_count,
                retry_after=self.config.window_size_seconds if not allowed else None
            )

        except Exception as e:
            self.logger.error("Fixed window rate limit check failed: %s", e)
            return RateLimitResult(
                allowed=True,
                current_usage=0,
                limit=self.config.requests_per_window,
                reset_time=datetime.now(timezone.utc) + timedelta(seconds=self.config.window_size_seconds)
            )

    async def reset_rate_limit(self, identifier: str) -> bool:
        """Reset fixed window counter."""
        if not self.redis_manager:
            return True

        try:
            client = self.redis_manager.get_client()
            window_start = self._get_current_window_start()
            key = f"{self._get_redis_key(identifier)}:{window_start}"
            client.delete(key)
            return True
        except Exception as e:
            self.logger.error("Failed to reset fixed window: %s", e)
            return False


class RateLimitMiddleware:
    """FastAPI middleware for rate limiting."""

    def __init__(
        self,
        app: FastAPI,
        configs: Dict[str, RateLimitConfig],
        redis_manager: Optional[RedisManager] = None,
        identifier_func: Optional[callable] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """Initialize rate limit middleware."""
        self.app = app
        self.configs = configs
        self.redis_manager = redis_manager
        self.identifier_func = identifier_func or self._default_identifier
        self.logger = logger or logging.getLogger("nova_forge.rate_limit.middleware")

        # Initialize rate limiters
        self.limiters: Dict[str, RateLimiter] = {}
        for name, config in configs.items():
            self.limiters[name] = self._create_limiter(config)

        self.logger.info("Rate limit middleware initialized with %d configurations", len(configs))

    def _create_limiter(self, config: RateLimitConfig) -> RateLimiter:
        """Create rate limiter based on algorithm."""
        if config.algorithm == RateLimitAlgorithm.TOKEN_BUCKET:
            return TokenBucketLimiter(config, self.redis_manager, self.logger)
        elif config.algorithm == RateLimitAlgorithm.SLIDING_WINDOW:
            return SlidingWindowLimiter(config, self.redis_manager, self.logger)
        elif config.algorithm == RateLimitAlgorithm.LEAKY_BUCKET:
            return LeakyBucketLimiter(config, self.redis_manager, self.logger)
        elif config.algorithm == RateLimitAlgorithm.FIXED_WINDOW:
            return FixedWindowLimiter(config, self.redis_manager, self.logger)
        else:
            raise ValueError(f"Unsupported rate limit algorithm: {config.algorithm}")

    async def __call__(self, request: Request, call_next):
        """Process request with rate limiting."""
        # Check if any rate limit applies to this request
        applicable_limiters = self._get_applicable_limiters(request)

        if not applicable_limiters:
            return await call_next(request)

        # Check each applicable rate limiter
        for limiter_name, limiter in applicable_limiters.items():
            config = self.configs[limiter_name]

            if not config.enabled:
                continue

            try:
                identifier = self.identifier_func(request, config)
                result = await limiter.check_rate_limit(identifier)

                if not result.allowed:
                    return self._create_rate_limit_response(result, config)

                # Add rate limit headers if enabled
                if config.include_headers:
                    response = await call_next(request)
                    self._add_rate_limit_headers(response, result, config)
                    return response

            except Exception as e:
                self.logger.error("Rate limit check failed for %s: %s", limiter_name, e)
                # Continue on error (fail open)

        return await call_next(request)

    def _get_applicable_limiters(self, request: Request) -> Dict[str, RateLimiter]:
        """Get rate limiters that apply to this request."""
        applicable = {}

        for name, limiter in self.limiters.items():
            config = self.configs[name]

            # Apply limiter based on scope and path matching
            if self._should_apply_limiter(request, config):
                applicable[name] = limiter

        return applicable

    def _should_apply_limiter(self, request: Request, config: RateLimitConfig) -> bool:
        """Check if rate limiter should apply to request."""
        # For now, apply all enabled limiters
        # In production, add path matching, endpoint-specific rules, etc.
        return config.enabled

    def _default_identifier(self, request: Request, config: RateLimitConfig) -> str:
        """Default identifier function based on scope."""
        if config.scope == RateLimitScope.GLOBAL:
            return "global"
        elif config.scope == RateLimitScope.USER:
            # Try to get user ID from request context
            user_id = getattr(request.state, "user_id", None)
            return user_id or f"anonymous:{self._get_client_ip(request)}"
        elif config.scope == RateLimitScope.IP:
            return self._get_client_ip(request)
        elif config.scope == RateLimitScope.ENDPOINT:
            return f"{request.method}:{request.url.path}"
        elif config.scope == RateLimitScope.API_KEY:
            # Try to get API key from headers
            api_key = request.headers.get("X-API-Key") or request.headers.get("Authorization")
            return api_key or f"no_key:{self._get_client_ip(request)}"
        else:
            return "unknown"

    def _get_client_ip(self, request: Request) -> str:
        """Get client IP address from request."""
        # Check common headers for real IP
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        return request.client.host if request.client else "unknown"

    def _create_rate_limit_response(self, result: RateLimitResult, config: RateLimitConfig) -> JSONResponse:
        """Create rate limit exceeded response."""
        message = config.custom_error_message or "Rate limit exceeded"

        headers = {}
        if config.include_headers:
            headers.update({
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": str(result.remaining_safe),
                "X-RateLimit-Reset": str(int(result.reset_time.timestamp())),
            })

            if result.retry_after:
                headers["Retry-After"] = str(result.retry_after)

        return JSONResponse(
            status_code=config.error_status_code,
            content={
                "error": "rate_limit_exceeded",
                "message": message,
                "limit": result.limit,
                "current_usage": result.current_usage,
                "retry_after": result.retry_after,
            },
            headers=headers
        )

    def _add_rate_limit_headers(self, response: Response, result: RateLimitResult, config: RateLimitConfig):
        """Add rate limit headers to successful response."""
        response.headers["X-RateLimit-Limit"] = str(result.limit)
        response.headers["X-RateLimit-Remaining"] = str(result.remaining_safe)
        response.headers["X-RateLimit-Reset"] = str(int(result.reset_time.timestamp()))


def create_rate_limiter(
    algorithm: RateLimitAlgorithm,
    config: RateLimitConfig,
    redis_manager: Optional[RedisManager] = None
) -> RateLimiter:
    """Factory function to create rate limiters."""
    if algorithm == RateLimitAlgorithm.TOKEN_BUCKET:
        return TokenBucketLimiter(config, redis_manager)
    elif algorithm == RateLimitAlgorithm.SLIDING_WINDOW:
        return SlidingWindowLimiter(config, redis_manager)
    elif algorithm == RateLimitAlgorithm.LEAKY_BUCKET:
        return LeakyBucketLimiter(config, redis_manager)
    elif algorithm == RateLimitAlgorithm.FIXED_WINDOW:
        return FixedWindowLimiter(config, redis_manager)
    else:
        raise ValueError(f"Unsupported algorithm: {algorithm}")


__all__ = [
    # Core classes
    "RateLimiter",
    "TokenBucketLimiter",
    "SlidingWindowLimiter",
    "LeakyBucketLimiter",
    "FixedWindowLimiter",

    # Configuration and results
    "RateLimitConfig",
    "RateLimitResult",
    "RateLimitExceeded",

    # Enums
    "RateLimitAlgorithm",
    "RateLimitScope",

    # Middleware
    "RateLimitMiddleware",

    # Factory
    "create_rate_limiter",
]