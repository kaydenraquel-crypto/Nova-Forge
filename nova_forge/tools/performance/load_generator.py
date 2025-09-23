"""Generate synthetic load to exercise Nova Forge profiling instrumentation."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'backend'))

from forge_orchestrator.profiling import (
    BottleneckDetector,
    MemoryAnalyzer,
    ProfilerSuite,
)


def _cpu_task(iterations: int) -> int:
    total = 1
    for value in range(1, iterations):
        total = (total * value) % 97_531
    return total


async def _io_task(concurrency: int, delay: float) -> None:
    async def _single() -> None:
        await asyncio.sleep(delay + random.random() * delay)
    await asyncio.gather(*[_single() for _ in range(concurrency)])


async def generate_load(
    duration: float,
    concurrency: int,
    iterations: int,
    delay: float,
    include_traces: bool,
) -> Dict[str, Any]:
    suite = ProfilerSuite()
    memory = MemoryAnalyzer()
    detector = BottleneckDetector()

    start = time.perf_counter()
    cycle = 0
    while time.perf_counter() - start < duration:
        suite.profile_block(f"cpu_cycle_{cycle}", _cpu_task, iterations)
        await suite.profile_async_block(f"io_cycle_{cycle}", _io_task, concurrency, delay)
        snapshot_cpu = suite.latest_snapshot(f"cpu_cycle_{cycle}")
        snapshot_io = suite.latest_snapshot(f"io_cycle_{cycle}")
        if snapshot_cpu:
            detector.ingest_snapshot(snapshot_cpu)
        if snapshot_io:
            detector.ingest_snapshot(snapshot_io)
        mem_sample = memory.sample(include_traces=include_traces)
        detector.ingest_memory(mem_sample)
        cycle += 1

    report = detector.analyze()
    snapshots = [snap.as_dict() for snap in suite.iter_snapshots()]
    cpu_values = [snap.get("cpu_percent", 0.0) for snap in snapshots]
    duration_values = [snap.get("duration_ms", 0.0) for snap in snapshots]
    memory_samples = list(memory.history())
    memory_values = [sample.rss_mb for sample in memory_samples]
    memory_mb = [finding.metadata.get("current_mb") for finding in report.findings if finding.category == "memory" and finding.metadata.get("current_mb") is not None]

    peak_candidates = [value for value in (memory_mb + memory_values) if value is not None]
    summary = {
        "cycles": cycle,
        "avg_cpu_percent": round(statistics.fmean(cpu_values), 2) if cpu_values else 0.0,
        "p95_duration_ms": round(_percentile(duration_values, 95), 2) if duration_values else 0.0,
        "snapshots": snapshots,
        "bottlenecks": [
            {
                "category": finding.category,
                "severity": finding.severity,
                "description": finding.description,
            }
            for finding in report.findings
        ],
        "regression_detected": report.regression_detected,
        "summary": report.summary,
        "peak_memory_mb": max(peak_candidates) if peak_candidates else None,
    }
    return summary


def _percentile(values, percentile: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(float(v) for v in values)
    k = (percentile / 100) * (len(sorted_values) - 1)
    lower = int(k)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = k - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic load for Nova Forge")
    parser.add_argument("--duration", type=float, default=5.0, help="Duration in seconds")
    parser.add_argument("--concurrency", type=int, default=8, help="Number of concurrent IO tasks")
    parser.add_argument("--iterations", type=int, default=50_000, help="Iterations per CPU cycle")
    parser.add_argument("--delay", type=float, default=0.01, help="Base delay for async tasks")
    parser.add_argument("--include-traces", action="store_true", help="Include tracemalloc snapshots")
    parser.add_argument("--json-out", type=Path, help="Optional JSON output path")
    args = parser.parse_args()

    result = asyncio.run(
        generate_load(
            duration=args.duration,
            concurrency=args.concurrency,
            iterations=args.iterations,
            delay=args.delay,
            include_traces=args.include_traces,
        )
    )

    print(json.dumps(result, indent=2))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
