"""Enhanced memory analysis with leak detection and optimization suggestions."""

from __future__ import annotations

import gc
import logging
import statistics
import threading
import time
import tracemalloc
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
import sys

import psutil

logger = logging.getLogger(__name__)
_MB = 1024 * 1024

__all__ = ["EnhancedMemoryAnalyzer", "MemoryLeakDetector", "MemoryOptimizer"]


@dataclass
class MemorySnapshot:
    """Comprehensive memory snapshot with detailed analysis."""

    timestamp: datetime
    rss_mb: float
    vms_mb: float
    shared_mb: float
    peak_mb: Optional[float] = None
    gc_stats: Dict[str, Any] = field(default_factory=dict)
    top_allocations: List[Dict[str, Any]] = field(default_factory=list)
    object_counts: Dict[str, int] = field(default_factory=dict)
    thread_count: int = 0
    file_descriptors: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "rss_mb": self.rss_mb,
            "vms_mb": self.vms_mb,
            "shared_mb": self.shared_mb,
            "peak_mb": self.peak_mb,
            "gc_stats": self.gc_stats,
            "top_allocations": self.top_allocations,
            "object_counts": self.object_counts,
            "thread_count": self.thread_count,
            "file_descriptors": self.file_descriptors,
            "metadata": self.metadata,
        }


@dataclass
class MemoryLeak:
    """Represents a detected memory leak."""

    location: str
    growth_rate_mb_per_hour: float
    current_size_mb: float
    first_detected: datetime
    confidence_score: float
    suggested_action: str
    stack_trace: Optional[List[str]] = None


class MemoryLeakDetector:
    """Detects memory leaks using statistical analysis and pattern recognition."""

    def __init__(
        self,
        window_size: int = 50,
        min_growth_rate: float = 1.0,  # MB/hour
        confidence_threshold: float = 0.8,
    ) -> None:
        self._window_size = window_size
        self._min_growth_rate = min_growth_rate
        self._confidence_threshold = confidence_threshold

        self._allocation_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=window_size))
        self._detected_leaks: Dict[str, MemoryLeak] = {}
        self._lock = threading.RLock()

    def analyze_allocation(self, location: str, size_bytes: int) -> Optional[MemoryLeak]:
        """Analyze an allocation for potential leaks."""
        timestamp = time.time()
        size_mb = size_bytes / _MB

        with self._lock:
            self._allocation_history[location].append((timestamp, size_mb))

            # Need sufficient data points for analysis
            if len(self._allocation_history[location]) < 10:
                return None

            return self._detect_leak_pattern(location)

    def _detect_leak_pattern(self, location: str) -> Optional[MemoryLeak]:
        """Detect leak patterns in allocation history."""
        history = self._allocation_history[location]
        if len(history) < 10:
            return None

        # Calculate growth rate using linear regression
        timestamps = [item[0] for item in history]
        sizes = [item[1] for item in history]

        if len(timestamps) < 2:
            return None

        # Simple linear regression
        n = len(timestamps)
        sum_x = sum(timestamps)
        sum_y = sum(sizes)
        sum_xy = sum(t * s for t, s in zip(timestamps, sizes))
        sum_x2 = sum(t * t for t in timestamps)

        # Avoid division by zero
        denominator = n * sum_x2 - sum_x * sum_x
        if abs(denominator) < 1e-10:
            return None

        slope = (n * sum_xy - sum_x * sum_y) / denominator
        intercept = (sum_y - slope * sum_x) / n

        # Convert slope to MB/hour
        growth_rate_mb_per_hour = slope * 3600

        # Check if growth rate exceeds threshold
        if growth_rate_mb_per_hour < self._min_growth_rate:
            return None

        # Calculate confidence using correlation coefficient
        mean_x = sum_x / n
        mean_y = sum_y / n

        numerator = sum((t - mean_x) * (s - mean_y) for t, s in zip(timestamps, sizes))
        var_x = sum((t - mean_x) ** 2 for t in timestamps)
        var_y = sum((s - mean_y) ** 2 for s in sizes)

        if var_x * var_y <= 0:
            return None

        correlation = numerator / (var_x * var_y) ** 0.5
        confidence_score = abs(correlation)

        if confidence_score < self._confidence_threshold:
            return None

        # Create leak detection
        current_size_mb = sizes[-1]
        first_detected = datetime.fromtimestamp(timestamps[0], timezone.utc)

        # Generate suggested action
        suggested_action = self._generate_suggestion(growth_rate_mb_per_hour, current_size_mb)

        leak = MemoryLeak(
            location=location,
            growth_rate_mb_per_hour=growth_rate_mb_per_hour,
            current_size_mb=current_size_mb,
            first_detected=first_detected,
            confidence_score=confidence_score,
            suggested_action=suggested_action,
        )

        self._detected_leaks[location] = leak
        return leak

    def _generate_suggestion(self, growth_rate: float, current_size: float) -> str:
        """Generate optimization suggestions based on leak characteristics."""
        if growth_rate > 10.0:
            return "CRITICAL: Investigate immediate - major memory leak detected"
        elif growth_rate > 5.0:
            return "HIGH: Review object lifecycle and caching strategies"
        elif growth_rate > 2.0:
            return "MEDIUM: Check for circular references and cleanup procedures"
        else:
            return "LOW: Monitor trend and consider periodic cleanup"

    def get_detected_leaks(self) -> List[MemoryLeak]:
        """Get all currently detected leaks."""
        with self._lock:
            return list(self._detected_leaks.values())

    def clear_leak(self, location: str) -> bool:
        """Clear a detected leak after remediation."""
        with self._lock:
            if location in self._detected_leaks:
                del self._detected_leaks[location]
                self._allocation_history[location].clear()
                return True
            return False


class MemoryOptimizer:
    """Provides memory optimization recommendations."""

    def __init__(self) -> None:
        self._recommendations: List[Dict[str, Any]] = []

    def analyze_memory_usage(self, snapshot: MemorySnapshot) -> List[Dict[str, Any]]:
        """Analyze memory usage and provide optimization recommendations."""
        recommendations = []

        # Check for high memory usage
        if snapshot.rss_mb > 1000:  # > 1GB
            recommendations.append({
                "type": "high_memory_usage",
                "severity": "high",
                "message": f"High memory usage detected: {snapshot.rss_mb:.1f} MB",
                "suggestion": "Consider implementing memory pooling or reducing cache sizes",
                "impact": "performance_degradation",
            })

        # Check GC statistics
        if snapshot.gc_stats:
            gc_collections = snapshot.gc_stats.get("collections", {})
            if gc_collections:
                total_collections = sum(gc_collections.values())
                if total_collections > 100:  # Frequent GC
                    recommendations.append({
                        "type": "frequent_gc",
                        "severity": "medium",
                        "message": f"Frequent garbage collection detected: {total_collections} collections",
                        "suggestion": "Review object creation patterns and consider object pooling",
                        "impact": "cpu_overhead",
                    })

        # Check thread count
        if snapshot.thread_count > 100:
            recommendations.append({
                "type": "high_thread_count",
                "severity": "medium",
                "message": f"High thread count: {snapshot.thread_count}",
                "suggestion": "Consider using thread pools or async patterns",
                "impact": "resource_exhaustion",
            })

        # Check file descriptors
        if snapshot.file_descriptors > 1000:
            recommendations.append({
                "type": "high_fd_count",
                "severity": "high",
                "message": f"High file descriptor count: {snapshot.file_descriptors}",
                "suggestion": "Check for file/socket leaks and implement proper cleanup",
                "impact": "resource_exhaustion",
            })

        # Analyze top allocations
        if snapshot.top_allocations:
            large_allocations = [
                alloc for alloc in snapshot.top_allocations
                if alloc.get("size_kb", 0) > 1024  # > 1MB
            ]

            if large_allocations:
                recommendations.append({
                    "type": "large_allocations",
                    "severity": "medium",
                    "message": f"Found {len(large_allocations)} large allocations",
                    "suggestion": "Review large object creation and consider streaming or chunking",
                    "impact": "memory_fragmentation",
                    "details": large_allocations[:5],  # Top 5
                })

        return recommendations

    def suggest_optimizations(self, history: List[MemorySnapshot]) -> List[Dict[str, Any]]:
        """Suggest optimizations based on memory usage history."""
        if len(history) < 5:
            return []

        optimizations = []

        # Analyze memory growth trend
        memory_values = [snapshot.rss_mb for snapshot in history]
        if len(memory_values) >= 2:
            growth_rate = (memory_values[-1] - memory_values[0]) / len(memory_values)

            if growth_rate > 5.0:  # Growing by >5MB per sample
                optimizations.append({
                    "type": "memory_growth",
                    "severity": "high",
                    "message": f"Memory growing at {growth_rate:.2f} MB per measurement",
                    "suggestion": "Implement memory monitoring and cleanup strategies",
                    "impact": "potential_oom",
                })

        # Check for memory spikes
        if len(memory_values) >= 10:
            baseline = statistics.median(memory_values[:-3])
            recent_max = max(memory_values[-3:])

            if recent_max > baseline * 1.5:  # 50% spike
                optimizations.append({
                    "type": "memory_spike",
                    "severity": "medium",
                    "message": f"Memory spike detected: {recent_max:.1f} MB (baseline: {baseline:.1f} MB)",
                    "suggestion": "Investigate recent operations for memory-intensive tasks",
                    "impact": "performance_impact",
                })

        return optimizations


class EnhancedMemoryAnalyzer:
    """Enhanced memory analyzer with leak detection and optimization."""

    def __init__(
        self,
        history_size: int = 100,
        enable_tracemalloc: bool = True,
        leak_detection: bool = True,
    ) -> None:
        self._history_size = max(10, history_size)
        self._enable_tracemalloc = enable_tracemalloc
        self._history: deque = deque(maxlen=history_size)
        self._process = psutil.Process()
        self._lock = threading.RLock()

        # Initialize tracemalloc if enabled
        if self._enable_tracemalloc and not tracemalloc.is_tracing():
            tracemalloc.start()

        # Initialize leak detector
        self.leak_detector = MemoryLeakDetector() if leak_detection else None
        self.optimizer = MemoryOptimizer()

    def capture_snapshot(self, include_detailed_analysis: bool = True) -> MemorySnapshot:
        """Capture a comprehensive memory snapshot."""
        timestamp = datetime.now(timezone.utc)

        # Get process memory info
        memory_info = self._process.memory_info()
        rss_mb = memory_info.rss / _MB
        vms_mb = memory_info.vms / _MB

        # Get additional memory info if available
        try:
            memory_full_info = self._process.memory_full_info()
            shared_mb = getattr(memory_full_info, 'shared', 0) / _MB
        except (AttributeError, psutil.AccessDenied):
            shared_mb = 0.0

        # Get tracemalloc data
        peak_mb = None
        top_allocations = []
        if self._enable_tracemalloc and tracemalloc.is_tracing():
            try:
                current, peak = tracemalloc.get_traced_memory()
                peak_mb = peak / _MB

                if include_detailed_analysis:
                    snapshot = tracemalloc.take_snapshot()
                    top_stats = snapshot.statistics("lineno")[:20]
                    top_allocations = [
                        {
                            "file": str(stat.traceback[0].filename),
                            "line": stat.traceback[0].lineno,
                            "size_kb": round(stat.size / 1024, 2),
                            "count": stat.count,
                        }
                        for stat in top_stats
                    ]

                    # Feed to leak detector
                    if self.leak_detector:
                        for stat in top_stats[:10]:  # Check top 10 for leaks
                            location = f"{stat.traceback[0].filename}:{stat.traceback[0].lineno}"
                            self.leak_detector.analyze_allocation(location, stat.size)

            except Exception as e:
                logger.debug("Failed to get tracemalloc data: %s", e)

        # Get GC statistics
        gc_stats = {}
        if include_detailed_analysis:
            try:
                gc_counts = gc.get_count()
                gc_stats = {
                    "collections": {f"gen_{i}": count for i, count in enumerate(gc_counts)},
                    "garbage_objects": len(gc.garbage),
                    "is_enabled": gc.isenabled(),
                }
            except Exception as e:
                logger.debug("Failed to get GC stats: %s", e)

        # Get object counts
        object_counts = {}
        if include_detailed_analysis:
            try:
                all_objects = gc.get_objects()
                type_counts = defaultdict(int)
                for obj in all_objects:
                    type_counts[type(obj).__name__] += 1

                # Get top 10 object types
                sorted_types = sorted(type_counts.items(), key=lambda x: x[1], reverse=True)
                object_counts = dict(sorted_types[:10])
            except Exception as e:
                logger.debug("Failed to get object counts: %s", e)

        # Get system info
        thread_count = self._process.num_threads()
        try:
            file_descriptors = self._process.num_fds()
        except (AttributeError, psutil.AccessDenied):
            file_descriptors = 0

        snapshot = MemorySnapshot(
            timestamp=timestamp,
            rss_mb=round(rss_mb, 3),
            vms_mb=round(vms_mb, 3),
            shared_mb=round(shared_mb, 3),
            peak_mb=round(peak_mb, 3) if peak_mb else None,
            gc_stats=gc_stats,
            top_allocations=top_allocations,
            object_counts=object_counts,
            thread_count=thread_count,
            file_descriptors=file_descriptors,
        )

        with self._lock:
            self._history.append(snapshot)

        return snapshot

    def get_memory_statistics(self, window_minutes: int = 30) -> Dict[str, Any]:
        """Get memory statistics over the specified time window."""
        with self._lock:
            if not self._history:
                return {}

            # Filter by time window
            cutoff_time = datetime.now(timezone.utc).timestamp() - (window_minutes * 60)
            recent_snapshots = [
                s for s in self._history
                if s.timestamp.timestamp() >= cutoff_time
            ]

            if not recent_snapshots:
                recent_snapshots = list(self._history)[-10:]  # Last 10 if no recent data

        if not recent_snapshots:
            return {}

        rss_values = [s.rss_mb for s in recent_snapshots]
        vms_values = [s.vms_mb for s in recent_snapshots]

        stats = {
            "sample_count": len(recent_snapshots),
            "window_minutes": window_minutes,
            "rss_mb": {
                "current": rss_values[-1],
                "min": min(rss_values),
                "max": max(rss_values),
                "mean": statistics.mean(rss_values),
                "median": statistics.median(rss_values),
            },
            "vms_mb": {
                "current": vms_values[-1],
                "min": min(vms_values),
                "max": max(vms_values),
                "mean": statistics.mean(vms_values),
                "median": statistics.median(vms_values),
            },
            "latest_snapshot": recent_snapshots[-1].to_dict(),
        }

        # Calculate growth rate
        if len(recent_snapshots) >= 2:
            time_span_hours = (
                recent_snapshots[-1].timestamp - recent_snapshots[0].timestamp
            ).total_seconds() / 3600

            if time_span_hours > 0:
                rss_growth_rate = (rss_values[-1] - rss_values[0]) / time_span_hours
                stats["growth_rate_mb_per_hour"] = round(rss_growth_rate, 3)

        return stats

    def detect_memory_issues(self) -> Dict[str, Any]:
        """Detect memory issues and provide recommendations."""
        issues = {
            "leaks": [],
            "optimizations": [],
            "alerts": [],
        }

        # Get leak detection results
        if self.leak_detector:
            issues["leaks"] = [
                {
                    "location": leak.location,
                    "growth_rate_mb_per_hour": leak.growth_rate_mb_per_hour,
                    "current_size_mb": leak.current_size_mb,
                    "confidence_score": leak.confidence_score,
                    "suggested_action": leak.suggested_action,
                    "first_detected": leak.first_detected.isoformat(),
                }
                for leak in self.leak_detector.get_detected_leaks()
            ]

        # Get optimization recommendations
        with self._lock:
            recent_snapshots = list(self._history)[-20:]  # Last 20 snapshots

        if recent_snapshots:
            latest_snapshot = recent_snapshots[-1]
            issues["optimizations"] = self.optimizer.analyze_memory_usage(latest_snapshot)

            if len(recent_snapshots) >= 5:
                historical_optimizations = self.optimizer.suggest_optimizations(recent_snapshots)
                issues["optimizations"].extend(historical_optimizations)

        # Generate alerts based on current state
        if recent_snapshots:
            latest = recent_snapshots[-1]

            if latest.rss_mb > 2000:  # > 2GB
                issues["alerts"].append({
                    "type": "high_memory_usage",
                    "severity": "critical",
                    "message": f"Very high memory usage: {latest.rss_mb:.1f} MB",
                })

            if latest.file_descriptors > 5000:
                issues["alerts"].append({
                    "type": "fd_leak",
                    "severity": "critical",
                    "message": f"Potential file descriptor leak: {latest.file_descriptors} open FDs",
                })

        return issues

    def reset_analysis(self) -> None:
        """Reset all analysis data."""
        with self._lock:
            self._history.clear()

        if self.leak_detector:
            self.leak_detector._detected_leaks.clear()
            self.leak_detector._allocation_history.clear()

    def export_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Export memory history for external analysis."""
        with self._lock:
            snapshots = list(self._history)

        if limit:
            snapshots = snapshots[-limit:]

        return [snapshot.to_dict() for snapshot in snapshots]