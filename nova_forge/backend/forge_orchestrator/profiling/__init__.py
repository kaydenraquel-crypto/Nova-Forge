"""Nova Forge performance profiling suite."""

from __future__ import annotations

import sys

from .profiler import ProfilerSuite, ProfilingSnapshot
from .memory_analyzer import MemoryAnalyzer, MemorySample
from .query_optimizer import QueryPerformanceMonitor, QueryInsight
from .cache_analyzer import CacheAdapter, CacheAnalyzer, CacheStats, RedisCacheAdapter
from .bottleneck_detector import BottleneckDetector, BottleneckReport

sys.modules.setdefault("backend.forge_orchestrator.forge_orchestrator.profiling", sys.modules[__name__])

__all__ = [
    "ProfilerSuite",
    "ProfilingSnapshot",
    "MemoryAnalyzer",
    "MemorySample",
    "QueryPerformanceMonitor",
    "QueryInsight",
    "CacheAdapter",
    "CacheAnalyzer",
    "CacheStats",
    "RedisCacheAdapter",
    "BottleneckDetector",
    "BottleneckReport",
]
