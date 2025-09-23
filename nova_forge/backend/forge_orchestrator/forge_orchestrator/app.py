"""FastAPI application definition for Nova Forge."""

from __future__ import annotations

import logging
import shlex
from typing import List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware as StarletteCore
from redis import Redis

from .api import router
from .api import monitoring_router
from .auth.middleware import (
    AuthenticationMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    RequestLoggingMiddleware,
)
try:
    from ..testing.api import router as testing_router
    from ..testing.dependencies import initialize_test_services, shutdown_test_services
    TESTING_AVAILABLE = True
except ImportError:
    TESTING_AVAILABLE = False
    testing_router = None
try:
    from .api.advanced_workflow_routes import router as advanced_workflow_router
    ADVANCED_WORKFLOWS_AVAILABLE = True
except ImportError:
    ADVANCED_WORKFLOWS_AVAILABLE = False
    advanced_workflow_router = None
from .cache.event_publisher import BaseEventPublisher, NullEventPublisher, RedisEventPublisher
from .cache.redis_client import (
    RedisClientConfig,
    RedisConnectionError,
    RedisManager,
    SentinelEndpoint,
)
from .config import get_settings
from .connector_service import ConnectorService, bootstrap_connector_service
from .persistence import (
    CheckpointRepository,
    ForgeSessionManager,
    TaskRepository,
    create_engine_from_settings,
    init_db,
)
from .runtime import ForgeRuntime, LangGraphAdapter, LangGraphUnavailableError
from .services import TaskService
from .telemetry import TelemetryEmitter
try:
    from ..profiling import (
        BottleneckDetector,
        CacheAnalyzer,
        MemoryAnalyzer,
        ProfilerSuite,
        QueryPerformanceMonitor,
        RedisCacheAdapter,
    )
except ImportError:
    # Fallback for missing profiling components
    class BottleneckDetector:
        pass
    class CacheAnalyzer:
        pass
    class MemoryAnalyzer:
        pass
    class ProfilerSuite:
        def __init__(self, metrics_recorder=None):
            pass
    class QueryPerformanceMonitor:
        def __init__(self, enable_monitoring=False, engine=None):
            pass
    class RedisCacheAdapter:
        pass
try:
    from ..telemetry.exporters import ExporterConfig, MetricExporterConfig
    from ..telemetry.instrumentation import TelemetrySettings, configure_telemetry
    from ..telemetry.sampling import SamplingConfig
except ImportError:
    # Fallback for missing telemetry components
    class ExporterConfig:
        def __init__(self, **kwargs):
            pass
    class MetricExporterConfig:
        def __init__(self, **kwargs):
            pass
    class TelemetrySettings:
        def __init__(self, **kwargs):
            pass
    def configure_telemetry(**kwargs):
        return None
    class SamplingConfig:
        def __init__(self, **kwargs):
            pass

logger = logging.getLogger("nova_forge.app")

settings = get_settings()
# TEMPORARY FIX: Force simulated connectors for local development/testing
settings.use_simulated_connectors = True
engine = create_engine_from_settings(settings)
init_db(engine)
session_manager = ForgeSessionManager(engine)
task_repository = TaskRepository(session_manager)
checkpoint_repository = CheckpointRepository(session_manager)


def _build_langgraph_adapter() -> Optional[LangGraphAdapter]:
    if not settings.langgraph_enabled:
        return None
    try:
        return LangGraphAdapter(checkpoint_repository)
    except LangGraphUnavailableError as exc:  # pragma: no cover - optional path
        logger.warning("LangGraph requested but unavailable: %s", exc)
        return None


def _parse_command(command: Optional[str]) -> Optional[List[str]]:
    if not command:
        return None
    return shlex.split(command)


def _parse_sentinel_endpoints(raw: List[str]) -> List[SentinelEndpoint]:
    endpoints: List[SentinelEndpoint] = []
    for value in raw:
        value = value.strip()
        if not value:
            continue
        endpoints.append(SentinelEndpoint.parse(value))
    return endpoints


def _build_redis_manager() -> Optional[RedisManager]:
    if not settings.redis_url and not settings.redis_sentinels:
        return None
    config = RedisClientConfig(
        url=settings.redis_url,
        password=settings.redis_password,
        sentinel_endpoints=tuple(_parse_sentinel_endpoints(settings.redis_sentinels)),
        sentinel_service=settings.redis_sentinel_service,
        sentinel_password=settings.redis_sentinel_password,
        ssl=settings.redis_ssl,
        socket_timeout=settings.redis_socket_timeout,
        retry_attempts=settings.redis_retry_attempts,
        retry_backoff_seconds=settings.redis_retry_backoff,
    )
    return RedisManager(config)


langgraph_adapter = _build_langgraph_adapter()
runtime = ForgeRuntime(
    enable_langgraph=settings.langgraph_enabled,
    langgraph_adapter=langgraph_adapter,
)
connector_service: ConnectorService = bootstrap_connector_service(
    simulated=settings.use_simulated_connectors,
    codex_command=_parse_command(settings.connector_codex_command),
    gemini_command=_parse_command(settings.connector_gemini_command),
    timeout=settings.connector_timeout_seconds,
)
initial_publisher: BaseEventPublisher = NullEventPublisher()
telemetry_emitter = TelemetryEmitter()
profiler_suite = ProfilerSuite(
    metrics_recorder=lambda event, payload: telemetry_emitter.emit(event, **payload)
)
memory_analyzer = MemoryAnalyzer()
if engine.dialect.name == "sqlite":
    query_monitor = QueryPerformanceMonitor(enable_monitoring=False)
else:
    query_monitor = QueryPerformanceMonitor(engine=engine)
cache_analyzer = CacheAnalyzer()
bottleneck_detector = BottleneckDetector()

service = TaskService(
    repository=task_repository,
    runtime=runtime,
    event_publisher=initial_publisher,
    connector_service=connector_service,
    telemetry=telemetry_emitter,
    profiler=profiler_suite,
    memory_analyzer=memory_analyzer,
    query_monitor=query_monitor,
    cache_analyzer=cache_analyzer,
    bottleneck_detector=bottleneck_detector,
)

app = FastAPI(title=settings.app_name)

# Add security middleware stack (order matters - reverse order of execution)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, requests_per_minute=120, requests_per_hour=2000)
app.add_middleware(AuthenticationMiddleware)

# Add CORS with restrictive origins
app.add_middleware(
    StarletteCore,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "https://localhost:3000", "https://localhost:3001"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"],
)

app.state.task_service = service
app.state.session_manager = session_manager
app.state.settings = settings
app.state.redis_manager: Optional[RedisManager] = None
app.state.redis: Optional[Redis] = None
app.state.event_publisher = initial_publisher
app.state.connector_service = connector_service
app.state.telemetry = telemetry_emitter
app.state.profiler_suite = profiler_suite
app.state.memory_analyzer = memory_analyzer
app.state.query_monitor = query_monitor
app.state.cache_analyzer = cache_analyzer
app.state.bottleneck_detector = bottleneck_detector
telemetry_runtime = None
try:
    telemetry_settings = TelemetrySettings(
        service_name=settings.otel_service_name or settings.app_name,
        service_version=settings.otel_service_version,
        environment=settings.environment,
        sampling=SamplingConfig(
            ratio=settings.otel_sampling_ratio,
            parent_based=True,
            always_on_paths=tuple(settings.otel_sampling_always_on),
            always_off_paths=tuple(settings.otel_sampling_always_off),
        ),
        exporters=ExporterConfig(
            enable_console=settings.otel_console_exporter,
            jaeger_host=settings.otel_jaeger_host,
            jaeger_port=settings.otel_jaeger_port,
            otlp_endpoint=settings.otel_otlp_endpoint,
            otlp_insecure=settings.otel_otlp_insecure,
            otlp_headers=tuple(settings.otel_otlp_headers),
        ),
        metrics=MetricExporterConfig(
            enabled=settings.otel_metrics_enabled,
            otlp_endpoint=(settings.otel_metrics_endpoint or settings.otel_otlp_endpoint),
            otlp_insecure=settings.otel_otlp_insecure,
            otlp_headers=tuple(settings.otel_otlp_headers),
            enable_console=settings.otel_metrics_console,
            export_interval_millis=settings.otel_metrics_export_interval_ms,
            export_timeout_millis=settings.otel_metrics_export_timeout_ms,
            overhead_warning_ratio=settings.otel_overhead_warning_ratio,
        ),
        excluded_urls=tuple(settings.otel_excluded_urls),
        capture_headers=tuple(settings.otel_capture_headers),
        instrument_sqlalchemy=settings.otel_instrument_sqlalchemy,
        instrument_redis=settings.otel_instrument_redis,
        instrument_http_clients=settings.otel_instrument_http_clients,
    )
    telemetry_runtime = configure_telemetry(
        settings=telemetry_settings,
        app=app,
        engine=engine,
    )
    if telemetry_runtime and telemetry_runtime.metrics:
        telemetry_emitter.set_metrics_handler(telemetry_runtime.metrics)
except Exception:
    logger.exception("Failed to configure telemetry instrumentation")
app.state.telemetry_runtime = telemetry_runtime
app.include_router(router)
app.include_router(monitoring_router)
if ADVANCED_WORKFLOWS_AVAILABLE and advanced_workflow_router:
    app.include_router(advanced_workflow_router)
if TESTING_AVAILABLE and testing_router:
    app.include_router(testing_router)


@app.on_event("startup")
async def _startup() -> None:  # pragma: no cover - runtime hook
    manager = _build_redis_manager()
    if not manager:
        return
    app.state.redis_manager = manager
    try:
        redis_client = manager.get_client()
        app.state.redis = redis_client
        publisher = RedisEventPublisher(
            manager,
            prefix=settings.redis_namespace,
            max_retries=settings.redis_retry_attempts,
            retry_backoff_seconds=settings.redis_retry_backoff,
        )
        app.state.event_publisher = publisher
        app.state.task_service.set_event_publisher(publisher)
        app.state.task_service.register_cache_adapter("redis", RedisCacheAdapter(manager))
        # Initialize test orchestration services
        if TESTING_AVAILABLE:
            initialize_test_services(session_manager, redis_client)
        logger.info("Connected to Redis")
    except RedisConnectionError as exc:
        logger.warning("Failed to connect to Redis: %s", exc)


@app.on_event("shutdown")
async def _shutdown() -> None:  # pragma: no cover - runtime hook
    manager: Optional[RedisManager] = getattr(app.state, "redis_manager", None)
    if manager is not None:
        manager.close()
        logger.info("Closed Redis manager")
    runtime = getattr(app.state, "telemetry_runtime", None)
    if runtime is not None:
        runtime.shutdown()
        logger.info("Telemetry instrumentation shut down")
    # Shutdown test orchestration services
    if TESTING_AVAILABLE:
        shutdown_test_services()
        logger.info("Test orchestration services shut down")


__all__ = ["app"]
