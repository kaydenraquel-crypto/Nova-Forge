"""Performance profiling and analysis for Nova Forge.

This module provides comprehensive performance profiling capabilities
with minimal overhead and detailed analysis.
"""

from __future__ import annotations

import asyncio
import cProfile
import io
import logging
import pstats
import time
import threading
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Callable, Union
from functools import wraps
import psutil

try:
    from opentelemetry import trace
    HAS_OTEL = True
except ImportError:
    HAS_OTEL = False


@dataclass
class ProfileResult:
    """Results from performance profiling."""

    # Metadata
    profile_id: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float

    # Function statistics
    total_calls: int
    function_stats: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # Top slow functions
    slowest_functions: List[Dict[str, Any]] = field(default_factory=list)

    # System metrics
    cpu_usage_percent: float = 0.0
    memory_usage_mb: float = 0.0
    peak_memory_mb: float = 0.0

    # Profile data (can be large)
    raw_stats: Optional[pstats.Stats] = None


class PerformanceProfiler:
    """High-performance profiler with minimal overhead."""

    def __init__(
        self,
        enable_detailed_profiling: bool = True,
        enable_system_monitoring: bool = True,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize performance profiler."""
        self.enable_detailed_profiling = enable_detailed_profiling
        self.enable_system_monitoring = enable_system_monitoring
        self.logger = logger or logging.getLogger("nova_forge.profiler")

        self._active_profiles: Dict[str, cProfile.Profile] = {}
        self._profile_counter = 0
        self._lock = threading.Lock()

    @contextmanager
    def profile(self, name: str = "profile"):
        """Context manager for profiling a code block."""
        profile_id = f"{name}_{self._profile_counter}"
        self._profile_counter += 1

        start_time = datetime.now(timezone.utc)
        start_memory = psutil.Process().memory_info().rss / 1024 / 1024

        profiler = None
        if self.enable_detailed_profiling:
            profiler = cProfile.Profile()
            with self._lock:
                self._active_profiles[profile_id] = profiler
            profiler.enable()

        try:
            yield profile_id

        finally:
            if profiler:
                profiler.disable()
                with self._lock:
                    self._active_profiles.pop(profile_id, None)

            end_time = datetime.now(timezone.utc)
            end_memory = psutil.Process().memory_info().rss / 1024 / 1024

            # Generate result
            result = self._analyze_profile(
                profile_id, profiler, start_time, end_time, start_memory, end_memory
            )

            self.logger.info(
                "Profile %s: %.3fs, %d calls, %.1fMB peak memory",
                profile_id,
                result.duration_seconds,
                result.total_calls,
                result.peak_memory_mb
            )

    @asynccontextmanager
    async def profile_async(self, name: str = "async_profile"):
        """Async context manager for profiling async code."""
        profile_id = f"{name}_{self._profile_counter}"
        self._profile_counter += 1

        start_time = datetime.now(timezone.utc)
        start_memory = psutil.Process().memory_info().rss / 1024 / 1024

        # For async profiling, we track at a higher level
        tracer = None
        span = None
        if HAS_OTEL:
            tracer = trace.get_tracer("nova_forge.profiler")
            span = tracer.start_span(f"profile_{profile_id}")

        try:
            yield profile_id

        finally:
            if span:
                span.end()

            end_time = datetime.now(timezone.utc)
            end_memory = psutil.Process().memory_info().rss / 1024 / 1024

            # Generate simplified result for async
            result = ProfileResult(
                profile_id=profile_id,
                start_time=start_time,
                end_time=end_time,
                duration_seconds=(end_time - start_time).total_seconds(),
                total_calls=1,  # Simplified for async
                memory_usage_mb=end_memory,
                peak_memory_mb=max(start_memory, end_memory)
            )

            self.logger.info(
                "Async profile %s: %.3fs, %.1fMB memory",
                profile_id,
                result.duration_seconds,
                result.memory_usage_mb
            )

    def profile_function(self, name: Optional[str] = None):
        """Decorator for profiling functions."""
        def decorator(func: Callable) -> Callable:
            profile_name = name or f"{func.__module__}.{func.__name__}"

            if asyncio.iscoroutinefunction(func):
                @wraps(func)
                async def async_wrapper(*args, **kwargs):
                    async with self.profile_async(profile_name):
                        return await func(*args, **kwargs)
                return async_wrapper
            else:
                @wraps(func)
                def sync_wrapper(*args, **kwargs):
                    with self.profile(profile_name):
                        return func(*args, **kwargs)
                return sync_wrapper

        return decorator

    def _analyze_profile(
        self,
        profile_id: str,
        profiler: Optional[cProfile.Profile],
        start_time: datetime,
        end_time: datetime,
        start_memory: float,
        end_memory: float
    ) -> ProfileResult:
        """Analyze profiling results."""

        duration = (end_time - start_time).total_seconds()
        peak_memory = max(start_memory, end_memory)

        if not profiler:
            return ProfileResult(
                profile_id=profile_id,
                start_time=start_time,
                end_time=end_time,
                duration_seconds=duration,
                total_calls=0,
                memory_usage_mb=end_memory,
                peak_memory_mb=peak_memory
            )

        # Capture profiler output
        output = io.StringIO()
        stats = pstats.Stats(profiler, stream=output)
        stats.sort_stats('cumulative')

        # Analyze function statistics
        function_stats = {}
        slowest_functions = []

        total_calls = stats.total_calls

        # Get top functions by cumulative time
        for func_info, (cc, nc, tt, ct, callers) in stats.stats.items():
            filename, line_no, func_name = func_info
            function_key = f"{filename}:{line_no}({func_name})"

            function_stats[function_key] = {
                "call_count": cc,
                "total_time": tt,
                "cumulative_time": ct,
                "time_per_call": tt / cc if cc > 0 else 0,
                "filename": filename,
                "line_number": line_no,
                "function_name": func_name
            }

            # Add to slowest functions list
            slowest_functions.append({
                "function": function_key,
                "cumulative_time": ct,
                "call_count": cc,
                "time_per_call": tt / cc if cc > 0 else 0
            })

        # Sort by cumulative time and take top 10
        slowest_functions.sort(key=lambda x: x["cumulative_time"], reverse=True)
        slowest_functions = slowest_functions[:10]

        return ProfileResult(
            profile_id=profile_id,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            total_calls=total_calls,
            function_stats=function_stats,
            slowest_functions=slowest_functions,
            memory_usage_mb=end_memory,
            peak_memory_mb=peak_memory,
            raw_stats=stats
        )

    def get_performance_snapshot(self) -> Dict[str, Any]:
        """Get current system performance snapshot."""
        process = psutil.Process()

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cpu_percent": process.cpu_percent(),
            "memory_mb": process.memory_info().rss / 1024 / 1024,
            "memory_percent": process.memory_percent(),
            "threads": process.num_threads(),
            "open_files": len(process.open_files()),
            "connections": len(process.connections()),
            "system_cpu": psutil.cpu_percent(),
            "system_memory": psutil.virtual_memory().percent,
            "active_profiles": len(self._active_profiles)
        }

    def profile_critical_path(self, operations: List[Callable]) -> List[ProfileResult]:
        """Profile a series of operations to identify bottlenecks."""
        results = []

        for i, operation in enumerate(operations):
            operation_name = f"critical_path_step_{i + 1}"

            with self.profile(operation_name) as profile_id:
                if asyncio.iscoroutinefunction(operation):
                    # For async operations, we need to run them
                    loop = asyncio.get_event_loop()
                    loop.run_until_complete(operation())
                else:
                    operation()

            # Note: In a real implementation, you'd capture and return the results
            # This is simplified for the example

        return results


__all__ = ["PerformanceProfiler", "ProfileResult"]