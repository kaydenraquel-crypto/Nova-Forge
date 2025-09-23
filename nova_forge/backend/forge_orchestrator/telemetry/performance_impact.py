"""Instrumentation performance impact estimation."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Optional

from opentelemetry.sdk.trace import TracerProvider

__all__ = ["PerformanceImpactReport", "estimate_provider_overhead"]


@dataclass(frozen=True)
class PerformanceImpactReport:
    """Result of an overhead estimation run."""

    iterations: int
    baseline_seconds: float
    instrumented_seconds: float

    @property
    def overhead_ratio(self) -> float:
        if self.baseline_seconds <= 0:
            return 0.0
        delta = self.instrumented_seconds - self.baseline_seconds
        if delta <= 0:
            return 0.0
        return delta / self.baseline_seconds

    @property
    def overhead_percent(self) -> float:
        return self.overhead_ratio * 100.0


def _measure_iterations(provider: TracerProvider, iterations: int) -> float:
    tracer = provider.get_tracer("nova_forge.telemetry.performance")
    start = perf_counter()
    for _ in range(iterations):
        with tracer.start_as_current_span("telemetry-benchmark"):
            pass
    provider.force_flush()
    return perf_counter() - start


def estimate_provider_overhead(
    provider: TracerProvider,
    *,
    iterations: int = 100,
) -> Optional[PerformanceImpactReport]:
    """Estimate the relative overhead introduced by the configured provider.

    The estimator compares the execution time of span creation against a
    baseline provider that has no processors attached.
    """

    if provider is None:
        return None

    baseline_provider = TracerProvider()
    baseline = _measure_iterations(baseline_provider, iterations)
    instrumented = _measure_iterations(provider, iterations)
    return PerformanceImpactReport(
        iterations=iterations,
        baseline_seconds=baseline,
        instrumented_seconds=instrumented,
    )

