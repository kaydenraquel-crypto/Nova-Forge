"""Helper decorators for caching function results in Redis."""

from __future__ import annotations

import functools
import hashlib
import pickle
from typing import Any, Callable, Optional

from .redis_client import RedisManager


CacheFunc = Callable[..., Any]
KeyBuilder = Callable[[tuple[Any, ...], dict[str, Any]], str]


def _default_key_builder(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    payload = pickle.dumps((args, kwargs), protocol=pickle.HIGHEST_PROTOCOL)
    return hashlib.sha256(payload).hexdigest()


def redis_cache(
    manager: RedisManager,
    *,
    namespace: str,
    ttl_seconds: Optional[int] = None,
    key_builder: KeyBuilder = _default_key_builder,
) -> Callable[[CacheFunc], CacheFunc]:
    """Return decorator that caches function results in Redis."""

    redis_namespace = namespace.strip(":")

    def decorator(func: CacheFunc) -> CacheFunc:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            client = manager.try_get_client()
            if client is None:
                return func(*args, **kwargs)
            cache_key = f"{redis_namespace}:{key_builder(args, kwargs)}"
            cached = client.get(cache_key)
            if cached is not None:
                return pickle.loads(cached)
            result = func(*args, **kwargs)
            data = pickle.dumps(result, protocol=pickle.HIGHEST_PROTOCOL)
            if ttl_seconds is None:
                client.set(cache_key, data)
            else:
                client.setex(cache_key, ttl_seconds, data)
            return result

        return wrapper  # type: ignore[return-value]

    return decorator


def invalidate_cache(
    manager: RedisManager,
    *,
    namespace: str,
    key: str,
) -> None:
    """Invalidate a previously cached value given its namespace and key."""

    client = manager.try_get_client()
    if client is None:
        return
    client.delete(f"{namespace.strip(':')}:{key}")


__all__ = ["redis_cache", "invalidate_cache"]
