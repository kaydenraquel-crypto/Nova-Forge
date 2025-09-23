"""CLI to run built-in Nova Forge performance benchmarks."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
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


def _cpu_bound(iterations: int) -> int:
    total = 0
    for value in range(iterations):
        total += value * value
    return total


async def _async_workload(concurrency: int, delay: float) -> None:
    async def _worker(identifier: int) -> None:
        await asyncio.sleep(delay + random.random() * delay)
    await asyncio.gather(*[_worker(i) for i in range(concurrency)])


def run_benchmark(iterations: int, concurrency: int, delay: float, include_traces: bool) -> Dict[str, Any]:
    suite = ProfilerSuite()
    memory = MemoryAnalyzer()
    detector = BottleneckDetector()

    suite.profile_block("cpu_workload", _cpu_bound, iterations)
    snapshot_cpu = suite.latest_snapshot("cpu_workload")
    if snapshot_cpu:
        detector.ingest_snapshot(snapshot_cpu)

    asyncio.run(suite.profile_async_block("async_workload", _async_workload, concurrency, delay))
    snapshot_async = suite.latest_snapshot("async_workload")
    if snapshot_async:
        detector.ingest_snapshot(snapshot_async)

    mem_sample = memory.sample(include_traces=include_traces)
    detector.ingest_memory(mem_sample)

    report = detector.analyze()

    summary = {
        "snapshots": [snap.as_dict() for snap in suite.iter_snapshots()],
        "memory": {
            "rss_mb": mem_sample.rss_mb,
            "peak_mb": mem_sample.peak_mb,
            "allocations": mem_sample.allocations,
        },
        "findings": [
            {
                "category": finding.category,
                "severity": finding.severity,
                "description": finding.description,
                "metadata": finding.metadata,
            }
            for finding in report.findings
        ],
        "regression_detected": report.regression_detected,
        "summary": report.summary,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Nova Forge performance benchmarks")
    parser.add_argument("--iterations", type=int, default=200_000, help="CPU workload iterations")
    parser.add_argument("--concurrency", type=int, default=10, help="Async workload concurrency")
    parser.add_argument("--delay", type=float, default=0.01, help="Base async delay in seconds")
    parser.add_argument("--include-traces", action="store_true", help="Capture tracemalloc allocations")
    parser.add_argument("--json-out", type=Path, help="Optional path to write JSON summary")
    args = parser.parse_args()

    result = run_benchmark(
        iterations=args.iterations,
        concurrency=args.concurrency,
        delay=args.delay,
        include_traces=args.include_traces,
    )

    print(json.dumps(result, indent=2))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
