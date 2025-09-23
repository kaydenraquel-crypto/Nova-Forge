# PERF-001 Profiling Suite Architecture

## Goals
- Deliver modular profiling components that align with Nova Forge observability principles and Phase 2 acceptance criteria.
- Provide actionable insights (profiling snapshots, query analysis, cache dynamics, bottleneck detection) with minimal runtime overhead.
- Integrate tightly with existing telemetry (`backend/forge_orchestrator/telemetry`) and optimization helpers while remaining testable in isolation.

## Module Responsibilities
- `profiler.py`: Orchestrates CPU/async profiling sessions, aggregates duration + system metrics, exposes decorators/context managers, and publishes structured telemetry events.
- `memory_analyzer.py`: Uses `psutil` + `tracemalloc` to track RSS, allocation hotspots, and leakage trends. Supports a rolling window for regression detection.
- `query_optimizer.py`: Wraps SQLAlchemy engines with timing hooks, reuses recommendation heuristics, and emits optimization suggestions + index candidates.
- `cache_analyzer.py`: Instruments Redis/LRU caches via pluggable adapters, captures hit/miss ratios, eviction patterns, and auto-tunes warmup policies.
- `bottleneck_detector.py`: Correlates profiler, memory, query, and cache telemetry to rank hotspots. Supports alert thresholds and regression comparisons against stored baselines.

## Data Flow
1. Profiling components collect metrics and emit structured payloads via the telemetry event bus (Redis streams + OTEL spans).
2. The bottleneck detector consumes these payloads and maintains an in-memory + persisted baseline (PostgreSQL `performance_baselines` table sketch).
3. Tooling scripts in `tools/performance/` orchestrate benchmarks, ingest profiler outputs, and generate markdown/JSON reports for operators.

## Baseline & Regression Handling
- Capture baseline snapshots (`ProfilingSnapshot`) tagged by environment, git SHA, and workload signature.
- Compare new runs to previous baselines with configurable tolerance (default 10% degradation threshold).
- Surface regressions through CLI exit codes (non-zero on severe regression) for CI integration.

## Integration Points
- Telemetry: Leverage `telemetry.metrics` to publish counters/histograms (`performance.cpu.usage`, `performance.cache.hit_ratio`, `performance.query.latency`).
- Task Orchestrator: Expose async APIs so LangGraph nodes can request profiling mid-run without blocking event loop.
- Tools: Provide CLI entry points (via `python -m tools.performance.benchmark_runner`) with rich output and optional JSON artifacts for automation.

## Testing Strategy
- Unit tests for each analyzer with synthetic data.
- Integration smoke test that profiles a sample async workload and generates a report snapshot.
- Performance script dry-run mode for CI (no heavy load by default).
