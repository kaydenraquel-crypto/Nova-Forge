"""Enhanced monitoring API routes for Nova Forge."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..telemetry.adaptive_sampling import AdaptiveSampler, PerformanceRegressionDetector
from ..telemetry.enhanced_metrics import EnhancedTelemetryMetrics
from ..telemetry.performance_testing import PerformanceTestSuite, BenchmarkRunner, LoadGenerator
from ..profiling.enhanced_memory_analyzer import EnhancedMemoryAnalyzer
from ..profiling.enhanced_query_optimizer import EnhancedQueryOptimizer
from ..monitoring.connector_health import get_health_monitor, ConnectorHealthStatus
from ..monitoring.circuit_breaker import CircuitBreakerState

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


# Request/Response Models
class SamplingConfigRequest(BaseModel):
    """Request to update sampling configuration."""
    base_ratio: float = Field(ge=0.0, le=1.0)
    max_ratio: float = Field(ge=0.0, le=1.0)
    min_ratio: float = Field(ge=0.0, le=1.0)
    cpu_threshold: float = Field(ge=0.0, le=100.0)
    memory_threshold: float = Field(ge=0.0, le=100.0)
    error_threshold: float = Field(ge=0.0, le=1.0)


class BenchmarkRequest(BaseModel):
    """Request to start a benchmark test."""
    test_type: str = Field(..., description="Type of benchmark test")
    duration_seconds: int = Field(default=30, ge=1, le=300)
    target_rate: Optional[int] = Field(default=None, ge=1)
    parameters: Dict[str, Any] = Field(default_factory=dict)


class ConnectorHealthResponse(BaseModel):
    """Response for connector health status."""
    connector_id: str
    status: str
    last_check: Optional[datetime]
    uptime_percentage: float
    error_rate: float
    average_latency: float
    circuit_breaker_state: str
    metadata: Dict[str, Any]


class PerformanceMetricsResponse(BaseModel):
    """Response for performance metrics."""
    timestamp: datetime
    cpu_usage_percent: float
    memory_usage_mb: float
    active_threads: int
    request_rate: float
    error_rate: float
    p95_latency_ms: float


# Global instances
_adaptive_sampler: Optional[AdaptiveSampler] = None
_regression_detector: Optional[PerformanceRegressionDetector] = None
_memory_analyzer: Optional[EnhancedMemoryAnalyzer] = None
_query_optimizer: Optional[EnhancedQueryOptimizer] = None
_performance_suite: Optional[PerformanceTestSuite] = None


def get_adaptive_sampler() -> AdaptiveSampler:
    """Get or create adaptive sampler instance."""
    global _adaptive_sampler
    if _adaptive_sampler is None:
        _adaptive_sampler = AdaptiveSampler()
    return _adaptive_sampler


def get_regression_detector() -> PerformanceRegressionDetector:
    """Get or create regression detector instance."""
    global _regression_detector
    if _regression_detector is None:
        _regression_detector = PerformanceRegressionDetector()
    return _regression_detector


def get_memory_analyzer() -> EnhancedMemoryAnalyzer:
    """Get or create memory analyzer instance."""
    global _memory_analyzer
    if _memory_analyzer is None:
        _memory_analyzer = EnhancedMemoryAnalyzer()
    return _memory_analyzer


def get_query_optimizer() -> EnhancedQueryOptimizer:
    """Get or create query optimizer instance."""
    global _query_optimizer
    if _query_optimizer is None:
        _query_optimizer = EnhancedQueryOptimizer()
    return _query_optimizer


def get_performance_suite() -> PerformanceTestSuite:
    """Get or create performance test suite instance."""
    global _performance_suite
    if _performance_suite is None:
        _performance_suite = PerformanceTestSuite()
    return _performance_suite


# Telemetry and Sampling Routes
@router.get("/telemetry/traces")
async def get_traces(
    limit: int = Query(default=100, ge=1, le=1000),
    status_filter: Optional[str] = Query(default=None),
    service_filter: Optional[str] = Query(default=None),
) -> JSONResponse:
    """Get distributed traces with filtering options."""
    # This would integrate with OpenTelemetry trace collection
    # For now, return mock data structure
    traces = {
        "traces": [],
        "total_count": 0,
        "filters_applied": {
            "limit": limit,
            "status_filter": status_filter,
            "service_filter": service_filter,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return JSONResponse(content=traces)


@router.get("/telemetry/spans/{trace_id}")
async def get_spans(trace_id: str) -> JSONResponse:
    """Get spans for a specific trace ID."""
    # This would retrieve actual spans from OpenTelemetry
    spans = {
        "trace_id": trace_id,
        "spans": [],
        "total_spans": 0,
        "trace_duration_ms": 0,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return JSONResponse(content=spans)


@router.get("/telemetry/sampling/stats")
async def get_sampling_stats() -> JSONResponse:
    """Get current sampling statistics."""
    sampler = get_adaptive_sampler()
    stats = sampler.get_statistics()
    return JSONResponse(content=stats)


@router.post("/telemetry/sampling/config")
async def update_sampling_config(config: SamplingConfigRequest) -> JSONResponse:
    """Update adaptive sampling configuration."""
    global _adaptive_sampler

    try:
        _adaptive_sampler = AdaptiveSampler(
            base_ratio=config.base_ratio,
            max_ratio=config.max_ratio,
            min_ratio=config.min_ratio,
            cpu_threshold=config.cpu_threshold,
            memory_threshold=config.memory_threshold,
            error_threshold=config.error_threshold,
        )

        return JSONResponse(content={
            "message": "Sampling configuration updated successfully",
            "new_config": config.dict(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    except Exception as e:
        logger.error(f"Failed to update sampling config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Performance Management Routes
@router.get("/performance/metrics")
async def get_performance_metrics(
    window_minutes: int = Query(default=30, ge=1, le=1440)
) -> PerformanceMetricsResponse:
    """Get current performance metrics."""
    memory_analyzer = get_memory_analyzer()
    stats = memory_analyzer.get_memory_statistics(window_minutes=window_minutes)

    # Mock performance metrics - would integrate with actual metrics collection
    metrics = PerformanceMetricsResponse(
        timestamp=datetime.now(timezone.utc),
        cpu_usage_percent=stats.get("latest_snapshot", {}).get("cpu_percent", 0),
        memory_usage_mb=stats.get("rss_mb", {}).get("current", 0),
        active_threads=stats.get("latest_snapshot", {}).get("thread_count", 0),
        request_rate=0.0,  # Would come from telemetry metrics
        error_rate=0.0,    # Would come from telemetry metrics
        p95_latency_ms=0.0,  # Would come from telemetry metrics
    )

    return metrics


@router.get("/performance/profiling")
async def get_profiling_data(
    component: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500)
) -> JSONResponse:
    """Get profiling data for system components."""
    memory_analyzer = get_memory_analyzer()

    profiling_data = {
        "memory_analysis": memory_analyzer.get_memory_statistics(),
        "detected_issues": memory_analyzer.detect_memory_issues(),
        "component_filter": component,
        "limit": limit,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    return JSONResponse(content=profiling_data)


@router.post("/performance/benchmark")
async def start_benchmark(
    request: BenchmarkRequest,
    background_tasks: BackgroundTasks,
) -> JSONResponse:
    """Start a performance benchmark test."""
    performance_suite = get_performance_suite()

    # Start benchmark in background
    task_id = f"benchmark_{int(datetime.now().timestamp())}"

    async def run_benchmark():
        try:
            if request.test_type == "telemetry_overhead":
                # Mock telemetry function for testing
                def mock_telemetry():
                    pass

                def mock_baseline():
                    pass

                result = await performance_suite.benchmark_runner.benchmark_telemetry_overhead(
                    mock_telemetry, mock_baseline, iterations=1000
                )

            elif request.test_type == "metric_collection":
                # Mock metric function
                def mock_metric():
                    pass

                result = await performance_suite.benchmark_runner.benchmark_metric_collection(
                    mock_metric,
                    target_rate=request.target_rate or 1000,
                    duration_seconds=request.duration_seconds
                )

            else:
                logger.error(f"Unknown benchmark type: {request.test_type}")
                return

            performance_suite.reporter.add_result(result)
            logger.info(f"Benchmark {task_id} completed successfully")

        except Exception as e:
            logger.error(f"Benchmark {task_id} failed: {e}")

    background_tasks.add_task(run_benchmark)

    return JSONResponse(content={
        "message": "Benchmark started",
        "task_id": task_id,
        "test_type": request.test_type,
        "estimated_duration_seconds": request.duration_seconds,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@router.get("/performance/bottlenecks")
async def get_bottlenecks() -> JSONResponse:
    """Get detected performance bottlenecks."""
    memory_analyzer = get_memory_analyzer()
    query_optimizer = get_query_optimizer()
    regression_detector = get_regression_detector()

    bottlenecks = {
        "memory_issues": memory_analyzer.detect_memory_issues(),
        "query_performance": query_optimizer.get_performance_insights(limit=10),
        "performance_regressions": regression_detector.get_all_regressions(),
        "recommendations": [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Generate recommendations based on detected issues
    if bottlenecks["memory_issues"]["leaks"]:
        bottlenecks["recommendations"].append({
            "type": "memory_leak",
            "priority": "high",
            "message": "Memory leaks detected - investigate object lifecycle",
        })

    if bottlenecks["query_performance"]:
        slow_queries = len([q for q in bottlenecks["query_performance"]
                          if q.get("query_info", {}).get("avg_time_ms", 0) > 1000])
        if slow_queries > 0:
            bottlenecks["recommendations"].append({
                "type": "slow_query",
                "priority": "medium",
                "message": f"{slow_queries} slow queries detected - consider optimization",
            })

    return JSONResponse(content=bottlenecks)


@router.put("/performance/optimize")
async def trigger_optimization(background_tasks: BackgroundTasks) -> JSONResponse:
    """Trigger automatic optimization procedures."""

    async def run_optimization():
        try:
            # Trigger garbage collection
            import gc
            gc.collect()

            # Reset performance analysis
            memory_analyzer = get_memory_analyzer()
            memory_analyzer.reset_analysis()

            # Reset query analysis
            query_optimizer = get_query_optimizer()
            query_optimizer.reset_analysis()

            logger.info("Optimization procedures completed")

        except Exception as e:
            logger.error(f"Optimization failed: {e}")

    background_tasks.add_task(run_optimization)

    return JSONResponse(content={
        "message": "Optimization procedures started",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


# Connector Health Routes
@router.get("/connectors/health")
async def get_all_connector_health() -> List[ConnectorHealthResponse]:
    """Get health status for all connectors."""
    health_monitor = get_health_monitor()
    all_health = health_monitor.get_all_connector_health()

    return [
        ConnectorHealthResponse(
            connector_id=health.connector_id,
            status=health.status.value,
            last_check=health.last_check,
            uptime_percentage=health.uptime_percentage,
            error_rate=health.error_rate,
            average_latency=health.average_latency,
            circuit_breaker_state=health.circuit_breaker_state,
            metadata=health.metadata,
        )
        for health in all_health.values()
    ]


@router.get("/connectors/{connector_id}/health")
async def get_connector_health(connector_id: str) -> ConnectorHealthResponse:
    """Get health status for a specific connector."""
    health_monitor = get_health_monitor()
    health = health_monitor.get_connector_health(connector_id)

    if not health:
        raise HTTPException(status_code=404, detail=f"Connector not found: {connector_id}")

    return ConnectorHealthResponse(
        connector_id=health.connector_id,
        status=health.status.value,
        last_check=health.last_check,
        uptime_percentage=health.uptime_percentage,
        error_rate=health.error_rate,
        average_latency=health.average_latency,
        circuit_breaker_state=health.circuit_breaker_state,
        metadata=health.metadata,
    )


@router.post("/connectors/{connector_id}/test")
async def test_connector_health(connector_id: str) -> JSONResponse:
    """Trigger a health test for a specific connector."""
    health_monitor = get_health_monitor()

    try:
        health_metrics = await health_monitor.check_connector_health(connector_id)

        return JSONResponse(content={
            "connector_id": connector_id,
            "test_completed": True,
            "status": health_metrics.status.value,
            "last_check": health_metrics.last_check.isoformat() if health_metrics.last_check else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Health test failed for {connector_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/connectors/{connector_id}/circuit")
async def control_circuit_breaker(
    connector_id: str,
    action: str = Query(..., regex="^(open|close|reset)$")
) -> JSONResponse:
    """Control circuit breaker for a connector."""
    health_monitor = get_health_monitor()

    if connector_id not in health_monitor.circuit_breakers:
        raise HTTPException(status_code=404, detail=f"Connector not found: {connector_id}")

    circuit_breaker = health_monitor.circuit_breakers[connector_id]

    try:
        if action == "open":
            circuit_breaker.force_open()
        elif action == "close":
            circuit_breaker.force_close()
        elif action == "reset":
            circuit_breaker.reset()

        return JSONResponse(content={
            "connector_id": connector_id,
            "action": action,
            "new_state": circuit_breaker.state.value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    except Exception as e:
        logger.error(f"Circuit breaker control failed for {connector_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/connectors/metrics")
async def get_connector_metrics(
    connector_id: Optional[str] = Query(default=None),
    window_minutes: int = Query(default=60, ge=1, le=1440)
) -> JSONResponse:
    """Get connector performance metrics."""
    health_monitor = get_health_monitor()

    if connector_id:
        # Get metrics for specific connector
        health = health_monitor.get_connector_health(connector_id)
        if not health:
            raise HTTPException(status_code=404, detail=f"Connector not found: {connector_id}")

        metrics = {
            "connector_id": connector_id,
            "metrics": {
                "error_rate": health.error_rate,
                "average_latency": health.average_latency,
                "success_rate": health.success_rate,
                "active_connections": health.active_connections,
                "total_requests": health.total_requests,
                "failed_requests": health.failed_requests,
            },
            "window_minutes": window_minutes,
        }
    else:
        # Get metrics for all connectors
        all_health = health_monitor.get_all_connector_health()
        metrics = {
            "all_connectors": {
                health.connector_id: {
                    "error_rate": health.error_rate,
                    "average_latency": health.average_latency,
                    "success_rate": health.success_rate,
                    "active_connections": health.active_connections,
                    "total_requests": health.total_requests,
                    "failed_requests": health.failed_requests,
                }
                for health in all_health.values()
            },
            "window_minutes": window_minutes,
        }

    metrics["timestamp"] = datetime.now(timezone.utc).isoformat()
    return JSONResponse(content=metrics)


# System Status Routes
@router.get("/system/status")
async def get_system_status() -> JSONResponse:
    """Get overall system health status."""
    health_monitor = get_health_monitor()
    memory_analyzer = get_memory_analyzer()

    # Get connector health summary
    all_health = health_monitor.get_all_connector_health()
    healthy_connectors = sum(1 for h in all_health.values()
                           if h.status == ConnectorHealthStatus.HEALTHY)
    total_connectors = len(all_health)

    # Get memory status
    memory_stats = memory_analyzer.get_memory_statistics()
    current_memory_mb = memory_stats.get("rss_mb", {}).get("current", 0)

    # Determine overall status
    if total_connectors == 0:
        overall_status = "unknown"
    elif healthy_connectors == total_connectors:
        overall_status = "healthy"
    elif healthy_connectors >= total_connectors * 0.8:  # 80% healthy
        overall_status = "degraded"
    else:
        overall_status = "unhealthy"

    status = {
        "overall_status": overall_status,
        "connectors": {
            "total": total_connectors,
            "healthy": healthy_connectors,
            "degraded": sum(1 for h in all_health.values()
                          if h.status == ConnectorHealthStatus.DEGRADED),
            "unhealthy": sum(1 for h in all_health.values()
                           if h.status == ConnectorHealthStatus.UNHEALTHY),
        },
        "memory": {
            "current_mb": current_memory_mb,
            "status": "normal" if current_memory_mb < 1000 else "high",
        },
        "monitoring": {
            "sampling_enabled": _adaptive_sampler is not None,
            "regression_detection_enabled": _regression_detector is not None,
            "memory_analysis_enabled": _memory_analyzer is not None,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    return JSONResponse(content=status)


@router.get("/system/alerts")
async def get_system_alerts(
    limit: int = Query(default=50, ge=1, le=500),
    severity: Optional[str] = Query(default=None, regex="^(critical|warning|info)$")
) -> JSONResponse:
    """Get system alerts and notifications."""
    health_monitor = get_health_monitor()
    alerts = health_monitor.get_recent_alerts(limit=limit)

    if severity:
        alerts = [alert for alert in alerts if alert.severity == severity]

    alert_data = {
        "alerts": [
            {
                "connector_id": alert.connector_id,
                "severity": alert.severity,
                "message": alert.message,
                "timestamp": alert.timestamp.isoformat(),
                "alert_type": alert.alert_type,
                "metadata": alert.metadata,
            }
            for alert in alerts
        ],
        "total_count": len(alerts),
        "filters": {
            "limit": limit,
            "severity": severity,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    return JSONResponse(content=alert_data)


# Performance Testing Routes
@router.post("/testing/load")
async def start_load_test(
    target_rps: int = Query(..., ge=1, le=10000),
    duration_seconds: int = Query(..., ge=1, le=300),
    background_tasks: BackgroundTasks,
) -> JSONResponse:
    """Start a load test."""
    performance_suite = get_performance_suite()
    test_id = f"load_test_{int(datetime.now().timestamp())}"

    async def run_load_test():
        try:
            # Mock target function for load testing
            async def mock_endpoint():
                await asyncio.sleep(0.01)  # Simulate work

            result = await performance_suite.load_generator.generate_http_load(
                mock_endpoint,
                target_rps=target_rps,
                duration_seconds=duration_seconds
            )

            performance_suite.reporter.add_result(result)
            logger.info(f"Load test {test_id} completed: {result.actual_rps:.1f} RPS achieved")

        except Exception as e:
            logger.error(f"Load test {test_id} failed: {e}")

    background_tasks.add_task(run_load_test)

    return JSONResponse(content={
        "message": "Load test started",
        "test_id": test_id,
        "target_rps": target_rps,
        "duration_seconds": duration_seconds,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@router.get("/testing/reports")
async def get_performance_reports() -> JSONResponse:
    """Get performance test reports."""
    performance_suite = get_performance_suite()
    report = performance_suite.reporter.generate_summary_report()

    return JSONResponse(content=report)


# Health check endpoint
@router.get("/health")
async def health_check() -> JSONResponse:
    """Health check endpoint for the monitoring system itself."""
    return JSONResponse(content={
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0",
        "components": {
            "adaptive_sampling": _adaptive_sampler is not None,
            "regression_detection": _regression_detector is not None,
            "memory_analysis": _memory_analyzer is not None,
            "query_optimization": _query_optimizer is not None,
            "performance_testing": _performance_suite is not None,
        }
    })