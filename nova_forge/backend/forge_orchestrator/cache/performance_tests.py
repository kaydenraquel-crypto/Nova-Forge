"""Ad-hoc performance harness for the Redis integration layer."""

from __future__ import annotations

import argparse
import statistics
import time
from typing import List

from .redis_client import RedisClientConfig, RedisManager, SentinelEndpoint


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Redis integration performance checks.")
    parser.add_argument("--url", help="Redis connection URL", default=None)
    parser.add_argument(
        "--sentinels",
        help="Comma-separated list of host:port sentinel endpoints",
        default="",
    )
    parser.add_argument(
        "--sentinel-service",
        help="Sentinel service name (master name)",
        default=None,
    )
    parser.add_argument("--iterations", type=int, default=1000, help="Number of SET/GET operations")
    parser.add_argument("--namespace", default="perf", help="Cache namespace for the workload")
    return parser.parse_args()


def _build_config(args: argparse.Namespace) -> RedisClientConfig:
    sentinels: List[SentinelEndpoint] = []
    if args.sentinels:
        sentinels = [SentinelEndpoint.parse(item.strip()) for item in args.sentinels.split(",") if item.strip()]
    return RedisClientConfig(
        url=args.url,
        sentinel_endpoints=tuple(sentinels),
        sentinel_service=args.sentinel_service,
    )


def run_benchmark(args: argparse.Namespace) -> None:
    config = _build_config(args)
    manager = RedisManager(config)
    client = manager.get_client()
    namespace = args.namespace.rstrip(":") + ":"
    timings = []
    for iteration in range(args.iterations):
        key = f"{namespace}{iteration}"
        payload = str(iteration)
        start = time.perf_counter()
        client.set(key, payload)
        client.get(key)
        timings.append(time.perf_counter() - start)
    mean = statistics.mean(timings)
    p95 = statistics.quantiles(timings, n=100)[94]
    ops = args.iterations * 2
    total_time = sum(timings)
    throughput = ops / total_time if total_time else 0.0
    print(f"Operations: {ops}")
    print(f"Mean latency: {mean * 1_000:.3f} ms")
    print(f"p95 latency: {p95 * 1_000:.3f} ms")
    print(f"Throughput: {throughput:.2f} ops/s")


if __name__ == "__main__":  # pragma: no cover - utility script
    run_benchmark(_parse_args())
