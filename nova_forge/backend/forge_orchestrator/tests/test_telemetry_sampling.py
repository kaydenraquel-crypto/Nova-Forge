import opentelemetry.sdk.trace.sampling as sampling
from opentelemetry.trace import SpanKind

from forge_orchestrator.telemetry.sampling import SamplingConfig, build_sampler


def test_router_sampler_respects_override_paths():
    config = SamplingConfig(
        ratio=0.0,
        parent_based=False,
        always_on_paths=["/critical"],
        always_off_paths=["/static"],
    )
    sampler = build_sampler(config)

    decision_on = sampler.should_sample(
        parent_context=None,
        trace_id=0,
        name="GET /critical",
        kind=SpanKind.SERVER,
        attributes={"http.route": "/critical"},
        links=(),
    )
    assert decision_on.decision == sampling.Decision.RECORD_AND_SAMPLE

    decision_off = sampler.should_sample(
        parent_context=None,
        trace_id=1,
        name="GET /static",
        kind=SpanKind.SERVER,
        attributes={"http.route": "/static"},
        links=(),
    )
    assert decision_off.decision == sampling.Decision.DROP
