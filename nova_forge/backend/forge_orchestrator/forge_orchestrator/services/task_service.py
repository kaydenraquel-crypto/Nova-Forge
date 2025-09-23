"""Domain services for orchestrating tasks."""

from __future__ import annotations

import json
from typing import Any

from connectors.protocols import ConnectorAction, ConnectorRequest, ConnectorResult

from ..connector_service import ConnectorService
from ..events import BaseEventPublisher, NullEventPublisher
from ..metrics import record_connector, record_run
from backend.forge_orchestrator.profiling import (
    BottleneckDetector,
    CacheAdapter,
    CacheAnalyzer,
    CacheStats,
    MemoryAnalyzer,
    ProfilerSuite,
    QueryPerformanceMonitor,
)
from ..runtime import ForgeRuntime
from ..schemas import ConnectorRunRecord, ForgeRun, ForgeRunRequest, Task, TaskCreate
from ..persistence.repositories import TaskRepository
from ..telemetry import TelemetryEmitter


class TaskService:
    """Coordinates persistence, runtime execution, and performance insight capture."""

    def __init__(
        self,
        repository: TaskRepository,
        runtime: ForgeRuntime,
        event_publisher: BaseEventPublisher | None = None,
        connector_service: ConnectorService | None = None,
        telemetry: TelemetryEmitter | None = None,
        *,
        profiler: ProfilerSuite | None = None,
        memory_analyzer: MemoryAnalyzer | None = None,
        query_monitor: QueryPerformanceMonitor | None = None,
        cache_analyzer: CacheAnalyzer | None = None,
        bottleneck_detector: BottleneckDetector | None = None,
    ) -> None:
        self._repository = repository
        self._runtime = runtime
        self._event_publisher: BaseEventPublisher = event_publisher or NullEventPublisher()
        self._connector_service = connector_service
        self._telemetry = telemetry or TelemetryEmitter()

        # Performance instrumentation components (optional)
        self._profiler = profiler
        self._memory_analyzer = memory_analyzer
        self._query_monitor = query_monitor
        self._cache_analyzer = cache_analyzer
        self._cache_targets: set[str] = set()
        self._cache_baselines: dict[str, CacheStats] = {}
        self._bottleneck_detector = bottleneck_detector

    def set_event_publisher(self, publisher: BaseEventPublisher) -> None:
        self._event_publisher = publisher

    def set_connector_service(self, connector_service: ConnectorService) -> None:
        self._connector_service = connector_service

    def register_cache_adapter(self, name: str, adapter: CacheAdapter) -> None:
        """Expose cache stats collection for profiling (noop if analyzer disabled)."""

        if not self._cache_analyzer:
            return
        try:
            self._cache_analyzer.register_adapter(name, adapter)
        except ValueError:
            # Adapter already registered; reuse existing wiring
            pass
        self._cache_targets.add(name)

    def create_or_update_task(self, payload: TaskCreate) -> Task:
        task, created = self._repository.upsert_task(payload)
        event_type = "task.created" if created else "task.updated"
        event_payload = {
            "task_id": task.task_id,
            "status": task.status.value,
            "required_capabilities": task.required_capabilities,
        }
        self._telemetry.emit(event_type, **event_payload)
        self._publish(event_type, event_payload)
        return task

    def list_tasks(self) -> list[Task]:
        return self._repository.list_tasks()

    def get_task(self, task_id: str) -> Task | None:
        return self._repository.get_task(task_id)

    def trigger_run(self, request: ForgeRunRequest) -> ForgeRun:
        task = self._repository.get_task(request.task_id)
        if not task:
            description = request.description or "Ad-hoc task triggered via /forge/runs"
            task, _ = self._repository.upsert_task(
                TaskCreate(task_id=request.task_id, description=description)
            )
            self._telemetry.emit("task.created", task_id=task.task_id, status=task.status.value)
            self._publish("task.created", {"task_id": task.task_id, "status": task.status.value})

        run_result, performance_info = self._run_with_profiling(task)
        plan, build_summary, log, status, thread_id, recommended_connectors = run_result
        log = list(log)

        if performance_info:
            log.append("Performance Summary:")
            for line in performance_info["log_lines"]:
                log.append(line)
            log.append(
                "Performance Details: "
                + json.dumps(performance_info["payload"], default=str, sort_keys=True)
            )
            summary_block = "\n".join(performance_info["log_lines"])
            build_summary = f"{build_summary}\n\nPerformance Summary\n{summary_block}".strip()

        run = self._repository.record_run(
            task_id=task.task_id,
            plan=plan,
            build_summary=build_summary,
            log=log,
            status=status,
            thread_id=thread_id,
        )

        if recommended_connectors:
            task = self._repository.update_connector_triggers(task.task_id, recommended_connectors)
            self._telemetry.emit(
                "connector.recommended",
                task_id=task.task_id,
                connectors=",".join(recommended_connectors),
            )

        task.status = status
        task.last_run_id = run.run_id
        run_event = {
            "task_id": task.task_id,
            "run_id": run.run_id,
            "status": run.status.value,
            "thread_id": thread_id,
        }
        record_run(run.status.value)
        self._telemetry.emit("run.completed", **run_event)
        self._publish("run.completed", run_event)
        self._trigger_connectors(task, run)
        return run

    def latest_run(self, task_id: str) -> ForgeRun | None:
        return self._repository.latest_run(task_id)

    def list_connector_runs(self, connector_name: str) -> list[ConnectorRunRecord]:
        return self._repository.list_connector_runs(connector_name)

    def record_manual_connector_result(
        self,
        task_id: str,
        connector_name: str,
        action: ConnectorAction,
        stage: str,
        request: ConnectorRequest,
        result: ConnectorResult,
    ) -> ConnectorRunRecord:
        task = self._repository.ensure_task(task_id)
        return self._record_connector_result(
            task=task,
            connector_name=connector_name,
            action=action,
            stage=stage,
            request=request,
            result=result,
            run_id=None,
        )

    def _run_with_profiling(
        self,
        task: Task,
    ) -> tuple[
        tuple[str, str, list[str], TaskStatus, str | None, list[str]],
        dict[str, Any] | None,
    ]:
        """Execute runtime with optional profiling instrumentation."""

        if not self._profiler:
            return self._runtime.run_task(task), None

        baseline_memory = (
            self._memory_analyzer.sample(include_traces=False)
            if self._memory_analyzer
            else None
        )

        result = self._profiler.profile_block(
            "forge.runtime.run_task",
            self._runtime.run_task,
            task,
        )
        snapshots = list(self._profiler.iter_snapshots())

        memory_sample = (
            self._memory_analyzer.sample(include_traces=True)
            if self._memory_analyzer
            else None
        )
        memory_regression = (
            self._memory_analyzer.detect_regression(tolerance_percent=10.0)
            if self._memory_analyzer
            else None
        )

        query_insights = (
            self._query_monitor.collect_insights()
            if self._query_monitor
            else []
        )

        cache_stats_objects: dict[str, CacheStats] = {}
        cache_stats_payload: dict[str, dict[str, Any]] = {}
        cache_regressions: dict[str, dict[str, Any]] = {}
        if self._cache_analyzer:
            for name in sorted(self._cache_targets):
                baseline = self._cache_baselines.get(name)
                try:
                    stats = self._cache_analyzer.capture_stats(name)
                except KeyError:
                    continue
                cache_stats_objects[name] = stats
                cache_stats_payload[name] = {
                    "hits": stats.hits,
                    "misses": stats.misses,
                    "evictions": stats.evictions,
                    "hit_ratio": round(stats.hit_ratio, 4),
                    "window_seconds": stats.window_seconds,
                }
                if baseline:
                    comparison = self._cache_analyzer.compare(name, baseline, tolerance=0.05)
                    if comparison:
                        cache_regressions[name] = comparison
                self._cache_baselines[name] = stats

        report_payload: dict[str, Any] | None = None
        if self._bottleneck_detector:
            detector = self._bottleneck_detector
            detector.reset()
            for snapshot in snapshots:
                detector.ingest_snapshot(snapshot)
            if memory_sample:
                detector.ingest_memory(memory_sample)
            if query_insights:
                detector.ingest_queries(query_insights)
            for stats in cache_stats_objects.values():
                detector.ingest_cache(stats)
            report = detector.analyze()
            report_payload = {
                "generated_at": report.generated_at.isoformat(),
                "summary": report.summary,
                "regression_detected": report.regression_detected,
                "findings": [
                    {
                        "category": finding.category,
                        "severity": finding.severity,
                        "description": finding.description,
                        "metadata": finding.metadata,
                    }
                    for finding in report.findings
                ],
            }

        query_payload: list[dict[str, Any]] = []
        for insight in query_insights:
            entry = {
                "query": insight.query,
                "avg_time_ms": insight.avg_time_ms,
                "execution_count": insight.execution_count,
                "severity": insight.severity,
                "recommendations": list(insight.recommendations),
                "index_suggestions": list(insight.index_suggestions),
                "extra": insight.extra,
            }
            if insight.last_executed:
                entry["last_executed"] = insight.last_executed.isoformat()
            query_payload.append(entry)

        cpu_peak = max((snap.cpu_percent or 0.0) for snap in snapshots) if snapshots else None
        duration_ms = max((snap.duration_ms or 0.0) for snap in snapshots) if snapshots else None
        memory_after = memory_sample.rss_mb if memory_sample else None

        summary_lines: list[str] = []
        if duration_ms is not None and cpu_peak is not None:
            summary_lines.append(f"- Runtime: {duration_ms:.1f} ms, CPU peak {cpu_peak:.1f}%")
        elif duration_ms is not None:
            summary_lines.append(f"- Runtime: {duration_ms:.1f} ms")
        if memory_after is not None:
            peak_val = (
                memory_sample.peak_mb
                if memory_sample and memory_sample.peak_mb is not None
                else None
            )
            if peak_val is not None:
                summary_lines.append(
                    f"- Memory: {memory_after:.2f} MB RSS (peak {peak_val:.2f} MB)"
                )
            else:
                summary_lines.append(f"- Memory: {memory_after:.2f} MB RSS")
        if memory_regression:
            summary_lines.append(
                "- Memory regression: +{inc:.2f}% (baseline {base:.2f} MB)".format(
                    inc=memory_regression["increase_percent"],
                    base=memory_regression["baseline_mb"],
                )
            )
        slow_queries = [
            insight
            for insight in query_insights
            if insight.severity in {"warning", "critical"}
            or insight.avg_time_ms > 500
        ]
        if slow_queries:
            top = slow_queries[0]
            summary_lines.append(
                f"- Slow queries: {len(slow_queries)} observed (top {top.avg_time_ms:.1f} ms)"
            )
        for name, details in cache_regressions.items():
            summary_lines.append(
                "- Cache {name}: hit ratio drop {delta:.3f} (baseline {base:.3f} -> current {cur:.3f})".format(
                    name=name,
                    delta=details.get("delta_ratio", 0.0),
                    base=details.get("baseline_hit_ratio", 0.0),
                    cur=details.get("current_hit_ratio", 0.0),
                )
            )
        if report_payload:
            if report_payload.get("summary"):
                summary_lines.append(f"- Bottlenecks: {report_payload['summary']}")
            if report_payload.get("regression_detected"):
                summary_lines.append("- Bottleneck detector flagged a regression")

        performance_payload = {
            "task_id": task.task_id,
            "snapshots": [snap.as_dict() for snap in snapshots],
            "memory": {
                "baseline_mb": baseline_memory.rss_mb if baseline_memory else None,
                "after_mb": memory_after,
                "peak_mb": (
                    memory_sample.peak_mb
                    if memory_sample and memory_sample.peak_mb is not None
                    else None
                ),
                "regression": memory_regression,
            },
            "query_insights": query_payload,
            "cache_stats": cache_stats_payload,
            "cache_regressions": cache_regressions,
            "bottlenecks": report_payload,
        }

        self._emit_performance_telemetry(
            task_id=task.task_id,
            duration_ms=duration_ms,
            cpu_peak=cpu_peak,
            memory_mb=memory_after,
            report=report_payload,
        )

        return result, {"payload": performance_payload, "log_lines": summary_lines}

    def _emit_performance_telemetry(
        self,
        *,
        task_id: str,
        duration_ms: float | None,
        cpu_peak: float | None,
        memory_mb: float | None,
        report: dict[str, Any] | None,
    ) -> None:
        summary = {
            "task_id": task_id,
            "regression_detected": bool(report and report.get("regression_detected")),
        }
        if duration_ms is not None:
            summary["duration_ms"] = round(duration_ms, 2)
        if cpu_peak is not None:
            summary["cpu_peak_percent"] = round(cpu_peak, 2)
        if memory_mb is not None:
            summary["memory_mb"] = round(memory_mb, 2)
        if len(summary) > 1:
            self._telemetry.emit("performance.summary", **summary)

    def _trigger_connectors(self, task: Task, run: ForgeRun) -> None:
        if not self._connector_service:
            return
        for stage in ("review", "audit"):
            executions = self._connector_service.run_stage_connectors(stage, task, run)
            for name, action, request, result in executions:
                recorded_stage = request.metadata.get("stage", stage)
                self._record_connector_result(
                    task=task,
                    connector_name=name,
                    action=action,
                    stage=recorded_stage,
                    request=request,
                    result=result,
                    run_id=run.run_id,
                )

    def _record_connector_result(
        self,
        task: Task,
        connector_name: str,
        action: ConnectorAction,
        stage: str,
        request: ConnectorRequest,
        result: ConnectorResult,
        run_id: str | None,
    ) -> ConnectorRunRecord:
        record = self._repository.record_connector_run(
            task_id=task.task_id,
            connector_name=connector_name,
            stage=stage,
            action=action.value,
            result=result,
            objective=request.objective,
        )
        connector_event = {
            "task_id": task.task_id,
            "run_id": run_id or task.last_run_id,
            "connector": connector_name,
            "stage": stage,
            "action": action.value,
            "status": result.status.value,
        }
        record_connector(connector_name, result.status.value)
        self._telemetry.emit("connector.completed", **connector_event)
        self._publish("connector.completed", connector_event)
        return record

    def _publish(self, channel: str, payload: dict) -> None:
        try:
            self._event_publisher.publish(channel, payload)
        except Exception:  # pragma: no cover - logging hook
            # TODO: Inject logger to capture publish failures.
            pass


__all__ = ["TaskService"]



