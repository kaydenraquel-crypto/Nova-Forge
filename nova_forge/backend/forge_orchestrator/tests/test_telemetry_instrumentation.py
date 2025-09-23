from fastapi import FastAPI
from opentelemetry import metrics as otel_metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace import TracerProvider

from forge_orchestrator.telemetry.exporters import ExporterConfig, MetricExporterConfig
from forge_orchestrator.telemetry.instrumentation import TelemetrySettings, configure_telemetry
from forge_orchestrator.telemetry.sampling import SamplingConfig


def test_configure_telemetry_sets_global_providers():
    app = FastAPI()
    settings = TelemetrySettings(
        service_name="nova-forge-test",
        service_version="1.2.3",
        environment="test",
        sampling=SamplingConfig(ratio=1.0),
        exporters=ExporterConfig(enable_console=True),
        metrics=MetricExporterConfig(
            enabled=True,
            enable_console=True,
            export_interval_millis=5000,
            export_timeout_millis=2000,
        ),
    )

    runtime = configure_telemetry(settings=settings, app=app)

    try:
        assert isinstance(runtime.tracer_provider, TracerProvider)
        assert trace.get_tracer_provider() is runtime.tracer_provider
        assert runtime.metrics is not None
    finally:
        runtime.shutdown()
        trace.set_tracer_provider(TracerProvider())
        otel_metrics.set_meter_provider(MeterProvider())
