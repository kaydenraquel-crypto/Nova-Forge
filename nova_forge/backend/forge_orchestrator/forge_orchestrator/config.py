"""Application configuration objects."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field


class Settings(BaseModel):
    """Runtime configuration for the orchestrator service."""

    app_name: str = "Nova Forge Orchestrator"
    environment: str = Field(default="local", description="Deployment environment name.")
    allow_mock_agents: bool = True
    langgraph_enabled: bool = False
    langgraph_checkpoint_path: str = "backend/forge_orchestrator/langgraph_state.sqlite"
    default_planner: str = "mock-planner"
    default_builder: str = "mock-builder"
    telemetry_endpoint: Optional[str] = None
    otel_service_name: Optional[str] = None
    otel_service_version: str = "0.1.0"
    otel_sampling_ratio: float = 1.0
    otel_sampling_always_on: List[str] = Field(default_factory=list)
    otel_sampling_always_off: List[str] = Field(default_factory=list)
    otel_console_exporter: bool = False
    otel_jaeger_host: Optional[str] = None
    otel_jaeger_port: int = 6831
    otel_otlp_endpoint: Optional[str] = None
    otel_otlp_insecure: bool = True
    otel_otlp_headers: List[str] = Field(default_factory=list)
    otel_metrics_enabled: bool = True
    otel_metrics_endpoint: Optional[str] = None
    otel_metrics_console: bool = False
    otel_metrics_export_interval_ms: int = 60000
    otel_metrics_export_timeout_ms: int = 10000
    otel_overhead_warning_ratio: float = 0.05
    otel_excluded_urls: List[str] = Field(default_factory=list)
    otel_capture_headers: List[str] = Field(default_factory=list)
    otel_instrument_sqlalchemy: bool = True
    otel_instrument_redis: bool = True
    otel_instrument_http_clients: bool = True
    database_url: str = "sqlite:///./nova_forge.db"
    sql_echo: bool = False
    redis_url: Optional[str] = None
    redis_password: Optional[str] = None
    redis_namespace: str = "forge"
    redis_sentinels: List[str] = Field(default_factory=list)
    redis_sentinel_service: Optional[str] = None
    redis_sentinel_password: Optional[str] = None
    redis_ssl: bool = False
    redis_socket_timeout: float = 5.0
    redis_retry_attempts: int = 3
    redis_retry_backoff: float = 0.2
    use_simulated_connectors: bool = False
    connector_codex_command: Optional[str] = None
    connector_gemini_command: Optional[str] = None
    connector_timeout_seconds: int = 300
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None



def _env_flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_path(name: str, default: str) -> str:
    value = os.getenv(name)
    if not value:
        return default
    return str(Path(value))


def _env_csv(name: str) -> List[str]:
    value = os.getenv(name)
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance; values can be overridden via environment variables."""

    return Settings(
        environment=os.getenv("FORGE_ENV", "local"),
        allow_mock_agents=_env_flag("FORGE_ALLOW_MOCK_AGENTS", True),
        langgraph_enabled=_env_flag("FORGE_LANGGRAPH_ENABLED", False),
        langgraph_checkpoint_path=_env_path(
            "FORGE_LANGGRAPH_CHECKPOINT_PATH", "backend/forge_orchestrator/langgraph_state.sqlite"
        ),
        default_planner=os.getenv("FORGE_DEFAULT_PLANNER", "mock-planner"),
        default_builder=os.getenv("FORGE_DEFAULT_BUILDER", "mock-builder"),
        telemetry_endpoint=os.getenv("FORGE_TELEMETRY_ENDPOINT"),
        database_url=os.getenv("FORGE_DATABASE_URL", "sqlite:///./nova_forge.db"),
        sql_echo=_env_flag("FORGE_SQL_ECHO", False),
        redis_url=os.getenv("FORGE_REDIS_URL"),
        redis_password=os.getenv("FORGE_REDIS_PASSWORD"),
        redis_namespace=os.getenv("FORGE_REDIS_NAMESPACE", "forge"),
        redis_sentinels=_env_csv("FORGE_REDIS_SENTINELS"),
        redis_sentinel_service=os.getenv("FORGE_REDIS_SENTINEL_SERVICE"),
        redis_sentinel_password=os.getenv("FORGE_REDIS_SENTINEL_PASSWORD"),
        redis_ssl=_env_flag("FORGE_REDIS_SSL", False),
        redis_socket_timeout=float(os.getenv("FORGE_REDIS_SOCKET_TIMEOUT", "5.0")),
        redis_retry_attempts=int(os.getenv("FORGE_REDIS_RETRY_ATTEMPTS", "3")),
        redis_retry_backoff=float(os.getenv("FORGE_REDIS_RETRY_BACKOFF", "0.2")),
        use_simulated_connectors=_env_flag("FORGE_USE_SIMULATED_CONNECTORS", False),
        connector_codex_command=os.getenv("FORGE_CONNECTOR_CODEX_CMD"),
        connector_gemini_command=os.getenv("FORGE_CONNECTOR_GEMINI_CMD"),
        connector_timeout_seconds=int(os.getenv("FORGE_CONNECTOR_TIMEOUT_SECONDS", "300")),
        llm_provider=os.getenv("FORGE_LLM_PROVIDER"),
        llm_model=os.getenv("FORGE_LLM_MODEL"),
        otel_service_name=os.getenv("FORGE_OTEL_SERVICE_NAME"),
        otel_service_version=os.getenv("FORGE_OTEL_SERVICE_VERSION", "0.1.0"),
        otel_sampling_ratio=float(os.getenv("FORGE_OTEL_SAMPLING_RATIO", "1.0")),
        otel_sampling_always_on=_env_csv("FORGE_OTEL_SAMPLING_ALWAYS_ON") or ["/api/telemetry/stream"],
        otel_sampling_always_off=_env_csv("FORGE_OTEL_SAMPLING_ALWAYS_OFF") or ["/health"],
        otel_console_exporter=_env_flag("FORGE_OTEL_CONSOLE_EXPORTER", False),
        otel_jaeger_host=os.getenv("FORGE_OTEL_JAEGER_HOST"),
        otel_jaeger_port=int(os.getenv("FORGE_OTEL_JAEGER_PORT", "6831")),
        otel_otlp_endpoint=os.getenv("FORGE_OTEL_OTLP_ENDPOINT") or os.getenv("FORGE_TELEMETRY_ENDPOINT"),
        otel_otlp_insecure=_env_flag("FORGE_OTEL_OTLP_INSECURE", True),
        otel_otlp_headers=_env_csv("FORGE_OTEL_OTLP_HEADERS"),
        otel_metrics_enabled=_env_flag("FORGE_OTEL_METRICS_ENABLED", True),
        otel_metrics_endpoint=os.getenv("FORGE_OTEL_METRICS_ENDPOINT"),
        otel_metrics_console=_env_flag("FORGE_OTEL_METRICS_CONSOLE", False),
        otel_metrics_export_interval_ms=int(os.getenv("FORGE_OTEL_METRICS_EXPORT_INTERVAL_MS", "60000")),
        otel_metrics_export_timeout_ms=int(os.getenv("FORGE_OTEL_METRICS_EXPORT_TIMEOUT_MS", "10000")),
        otel_overhead_warning_ratio=float(os.getenv("FORGE_OTEL_OVERHEAD_WARNING_RATIO", "0.05")),
        otel_excluded_urls=_env_csv("FORGE_OTEL_EXCLUDED_URLS") or ["/health", "/metrics"],
        otel_capture_headers=_env_csv("FORGE_OTEL_CAPTURE_HEADERS") or ["x-request-id", "x-correlation-id"],
        otel_instrument_sqlalchemy=_env_flag("FORGE_OTEL_INSTRUMENT_SQLALCHEMY", True),
        otel_instrument_redis=_env_flag("FORGE_OTEL_INSTRUMENT_REDIS", True),
        otel_instrument_http_clients=_env_flag("FORGE_OTEL_INSTRUMENT_HTTP_CLIENTS", True),
    )
