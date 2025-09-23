#!/usr/bin/env python3
"""Demonstration of PERF-001 profiling suite integration with OpenTelemetry.

This script shows how the performance profiling toolkit integrates with the
existing CODEX-004 OpenTelemetry instrumentation for comprehensive observability.
"""

from __future__ import annotations

import asyncio
import json
import sys
import os
from typing import Any, Dict, Optional

# Add backend to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'backend'))

from forge_orchestrator.profiling import (
    ProfilerSuite,
    MemoryAnalyzer,
    BottleneckDetector,
    QueryPerformanceMonitor,
    CacheAnalyzer,
    RedisCacheAdapter,
)
from forge_orchestrator.telemetry import (
    TelemetrySettings,
    TelemetryRuntime,
    configure_telemetry,
)
from forge_orchestrator.telemetry.metrics import MetricAttributes, TelemetryMetrics


class PerformanceProfilerWithTelemetry:
    """Enhanced profiler that integrates with OpenTelemetry metrics."""

    def __init__(self, telemetry_runtime: Optional[TelemetryRuntime] = None):
        self.profiler_suite = ProfilerSuite()
        self.memory_analyzer = MemoryAnalyzer()
        self.bottleneck_detector = BottleneckDetector()
        self.telemetry_runtime = telemetry_runtime

        # Set up profiler with metrics recording if telemetry is available
        if telemetry_runtime and telemetry_runtime.metrics:
            self.profiler_suite = ProfilerSuite(
                metrics_recorder=self._record_performance_metrics
            )

    def _record_performance_metrics(self, event: str, payload: Dict[str, Any]) -> None:
        """Record performance metrics to OpenTelemetry."""
        if not self.telemetry_runtime or not self.telemetry_runtime.metrics:
            return

        # Map profiling events to telemetry events
        if event == "performance.profile":
            # Record custom performance metrics
            self.telemetry_runtime.metrics.record_event("performance.profiled", payload)

    async def profile_workload(self, name: str, workload_func, *args, **kwargs) -> Dict[str, Any]:
        """Profile a workload and capture comprehensive metrics."""

        # Profile the workload
        if asyncio.iscoroutinefunction(workload_func):
            result = await self.profiler_suite.profile_async_block(name, workload_func, *args, **kwargs)
        else:
            result = self.profiler_suite.profile_block(name, workload_func, *args, **kwargs)

        # Capture memory metrics
        memory_sample = self.memory_analyzer.sample(include_traces=True)

        # Get profiling snapshot
        snapshot = self.profiler_suite.latest_snapshot(name)
        if snapshot:
            self.bottleneck_detector.ingest_snapshot(snapshot)

        self.bottleneck_detector.ingest_memory(memory_sample)

        # Generate bottleneck analysis
        bottleneck_report = self.bottleneck_detector.analyze()

        # Compile comprehensive performance report
        performance_report = {
            "workload_name": name,
            "profiling_snapshot": snapshot.as_dict() if snapshot else None,
            "memory_analysis": {
                "current_rss_mb": memory_sample.rss_mb,
                "peak_mb": memory_sample.peak_mb,
                "allocations_count": len(memory_sample.allocations) if memory_sample.allocations else 0,
            },
            "bottleneck_analysis": {
                "regression_detected": bottleneck_report.regression_detected,
                "findings_count": len(bottleneck_report.findings),
                "findings": [
                    {
                        "category": finding.category,
                        "severity": finding.severity,
                        "description": finding.description,
                    }
                    for finding in bottleneck_report.findings
                ],
                "summary": bottleneck_report.summary,
            },
            "result": str(result) if result is not None else None,
        }

        return performance_report


async def demo_cpu_workload(iterations: int = 50000) -> int:
    """Demo CPU-intensive workload."""
    total = 0
    for i in range(iterations):
        total += i * i
    return total


async def demo_async_workload(concurrency: int = 5, delay: float = 0.01) -> str:
    """Demo async I/O workload."""
    async def worker(worker_id: int) -> str:
        await asyncio.sleep(delay)
        return f"worker_{worker_id}_completed"

    results = await asyncio.gather(*[worker(i) for i in range(concurrency)])
    return f"completed_{len(results)}_tasks"


def demo_memory_workload() -> list:
    """Demo memory-intensive workload."""
    # Create some memory pressure
    large_list = [i * j for i in range(1000) for j in range(100)]
    return large_list[:100]  # Return smaller subset


async def main():
    """Main demonstration function."""

    print("Initializing Nova Forge Performance Profiling Suite with OpenTelemetry Integration")
    print("=" * 80)

    # Configure telemetry settings
    telemetry_settings = TelemetrySettings(
        service_name="nova-forge-profiler-demo",
        service_version="1.0.0",
        environment="development",
    )

    print(f"Configuring telemetry for service: {telemetry_settings.service_name}")

    # Initialize telemetry runtime (without actual exporters for demo)
    telemetry_runtime = configure_telemetry(settings=telemetry_settings)

    # Initialize performance profiler with telemetry integration
    profiler = PerformanceProfilerWithTelemetry(telemetry_runtime)

    print("Performance profiling suite initialized with OpenTelemetry integration")
    print()

    # Demonstrate various workload profiling
    workloads = [
        ("CPU Intensive", demo_cpu_workload, (75000,), {}),
        ("Async I/O", demo_async_workload, (8, 0.005), {}),
        ("Memory Intensive", demo_memory_workload, (), {}),
    ]

    all_reports = []

    for workload_name, workload_func, args, kwargs in workloads:
        print(f"Profiling {workload_name} workload...")

        try:
            report = await profiler.profile_workload(
                f"{workload_name.lower().replace(' ', '_')}_workload",
                workload_func,
                *args,
                **kwargs
            )
            all_reports.append(report)

            # Display key metrics
            snapshot = report.get("profiling_snapshot", {})
            memory = report.get("memory_analysis", {})
            bottlenecks = report.get("bottleneck_analysis", {})

            print(f"   Duration: {snapshot.get('duration_ms', 0):.2f}ms")
            print(f"   Memory: {memory.get('current_rss_mb', 0):.2f}MB")
            print(f"   CPU: {snapshot.get('cpu_percent', 0):.1f}%")
            print(f"   Bottlenecks: {bottlenecks.get('findings_count', 0)} findings")

            if bottlenecks.get('regression_detected'):
                print(f"   [WARNING] Performance regression detected!")

            print()

        except Exception as e:
            print(f"   [ERROR] Error profiling {workload_name}: {e}")
            print()

    # Generate summary report
    print("Performance Profiling Summary")
    print("-" * 40)

    total_regressions = sum(1 for report in all_reports if report.get("bottleneck_analysis", {}).get("regression_detected"))
    avg_duration = sum(report.get("profiling_snapshot", {}).get("duration_ms", 0) for report in all_reports) / len(all_reports)
    max_memory = max((report.get("memory_analysis", {}).get("current_rss_mb", 0) for report in all_reports), default=0)

    print(f"Total workloads profiled: {len(all_reports)}")
    print(f"Performance regressions detected: {total_regressions}")
    print(f"Average workload duration: {avg_duration:.2f}ms")
    print(f"Peak memory usage: {max_memory:.2f}MB")
    print()

    # Show OpenTelemetry integration status
    print("OpenTelemetry Integration Status")
    print("-" * 35)
    print(f"Tracer provider active: {'YES' if telemetry_runtime.tracer_provider else 'NO'}")
    print(f"Metrics provider active: {'YES' if telemetry_runtime.meter_provider else 'NO'}")
    print(f"Performance metrics recording: {'YES' if telemetry_runtime.metrics else 'NO'}")
    print()

    print("Key Features Demonstrated:")
    print("   [OK] CPU, memory, and I/O profiling")
    print("   [OK] Automated bottleneck detection")
    print("   [OK] Performance regression analysis")
    print("   [OK] OpenTelemetry metrics integration")
    print("   [OK] Comprehensive performance reporting")
    print()

    # Output detailed reports as JSON for further analysis
    detailed_output = {
        "demo_metadata": {
            "service_name": telemetry_settings.service_name,
            "environment": telemetry_settings.environment,
            "total_workloads": len(all_reports),
            "regressions_detected": total_regressions,
        },
        "workload_reports": all_reports,
        "summary_metrics": {
            "avg_duration_ms": avg_duration,
            "peak_memory_mb": max_memory,
            "total_findings": sum(report.get("bottleneck_analysis", {}).get("findings_count", 0) for report in all_reports),
        }
    }

    print("Detailed performance report available in JSON format")
    print("   Use --json flag to output structured data for analysis")

    if "--json" in sys.argv:
        print(json.dumps(detailed_output, indent=2))

    # Cleanup telemetry
    print("Shutting down telemetry runtime...")
    telemetry_runtime.shutdown()
    print("Demo completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())