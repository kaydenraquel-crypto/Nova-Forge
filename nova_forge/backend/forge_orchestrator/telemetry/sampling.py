"""Sampling helpers for Nova Forge telemetry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

from opentelemetry.sdk.trace.sampling import (
    ALWAYS_OFF,
    ALWAYS_ON,
    ParentBased,
    Sampler,
    Decision,
    SamplingResult,
    TraceIdRatioBased,
)
from opentelemetry.trace import TraceState

__all__ = ["SamplingConfig", "build_sampler", "classify_route"]


@dataclass(frozen=True)
class SamplingConfig:
    """Configuration for Nova Forge tracing sampling."""

    ratio: float = 1.0
    parent_based: bool = True
    always_on_paths: Sequence[str] = field(default_factory=tuple)
    always_off_paths: Sequence[str] = field(default_factory=tuple)


def _normalize_path(path: str) -> str:
    if not path:
        return ""
    value = path.strip().lower()
    if value.endswith("/") and value != "/":
        value = value[:-1]
    return value


class _RouterAwareSampler(Sampler):
    """Sampler that forces sampling decisions for configured routes."""

    def __init__(
        self,
        ratio: float,
        always_on_paths: Iterable[str],
        always_off_paths: Iterable[str],
    ) -> None:
        self._ratio = max(0.0, min(1.0, ratio))
        self._ratio_sampler = TraceIdRatioBased(self._ratio)
        self._always_on = {_normalize_path(item) for item in always_on_paths}
        self._always_off = {_normalize_path(item) for item in always_off_paths}

    def should_sample(  # type: ignore[override]
        self,
        parent_context,
        trace_id: int,
        name: str,
        kind,
        attributes: Mapping[str, object] | None,
        links,
    ) -> SamplingResult:
        route = classify_route(name, attributes)
        if route in self._always_on:
            return SamplingResult(
                decision=Decision.RECORD_AND_SAMPLE,
                attributes=dict(attributes or {}),
                trace_state=TraceState(),
            )
        if route in self._always_off:
            return SamplingResult(
                decision=Decision.DROP,
                attributes=dict(attributes or {}),
                trace_state=TraceState(),
            )
        return self._ratio_sampler.should_sample(
            parent_context,
            trace_id,
            name,
            kind,
            attributes,
            links,
        )

    def get_description(self) -> str:
        return (
            "RouterAwareSampler(" f"ratio={self._ratio}, "
            f"always_on={len(self._always_on)}, always_off={len(self._always_off)})"
        )


def classify_route(name: str, attributes: Mapping[str, object] | None) -> str:
    """Return the normalized route path for sampling decisions."""

    if attributes:
        for key in ("http.route", "http.target", "net.peer.name"):
            value = attributes.get(key)
            if isinstance(value, str):
                normalized = _normalize_path(value)
                if normalized:
                    return normalized
    return _normalize_path(name)


def build_sampler(config: SamplingConfig) -> Sampler:
    """Return a sampler configured for Nova Forge."""

    ratio = max(0.0, min(1.0, config.ratio))
    if ratio >= 1.0 and not config.always_on_paths and not config.always_off_paths:
        return ALWAYS_ON

    router_sampler = _RouterAwareSampler(ratio, config.always_on_paths, config.always_off_paths)

    if ratio <= 0.0 and not config.always_on_paths:
        return ALWAYS_OFF

    if config.parent_based:
        return ParentBased(router_sampler)

    return router_sampler
