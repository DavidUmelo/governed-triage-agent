"""OpenTelemetry tracing, already set up. You decide what goes in the spans.

In your agent, once at startup:

    from telemetry import setup_tracing
    setup_tracing(service_name="triage-agent", service_version="0.1.0")

Then create spans the usual OpenTelemetry way, anywhere in your code:

    from opentelemetry import trace
    tracer = trace.get_tracer("triage-agent")
    with tracer.start_as_current_span("tool_call") as span:
        span.set_attribute("tool.name", "get_ticket")

Each finished span is written as one JSON line to TRACES_FILE (default
traces/traces.jsonl), so you can watch a run live with `tail -f traces/traces.jsonl`.

In tests, capture spans in memory instead of the file:

    from telemetry import capture_spans
    with capture_spans() as spans:
        run_agent(...)
    finished = spans.get_finished_spans()

Everything you put in a span ends up in the file. Keeping secrets and sensitive ticket
content out of it is your job.
"""
import os
from contextlib import contextmanager
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

DEFAULT_TRACES_FILE = "traces/traces.jsonl"

__all__ = ["setup_tracing", "capture_spans", "DEFAULT_TRACES_FILE"]


class _Router(SpanExporter):
    """Sends spans to the current target. OpenTelemetry allows only one global tracer
    provider per process, so tests swap the target instead of the provider."""

    def __init__(self):
        self.target = None

    def export(self, spans):
        return self.target.export(spans) if self.target else SpanExportResult.SUCCESS

    def shutdown(self):
        pass


_router = _Router()
_provider = None


def _ensure_provider(service_name, service_version):
    global _provider
    if _provider is None:
        attrs = {"service.name": service_name}
        if service_version:
            attrs["service.version"] = service_version
        _provider = TracerProvider(resource=Resource.create(attrs))
        # Simple (not batched) so each span reaches the file as soon as it ends.
        _provider.add_span_processor(SimpleSpanProcessor(_router))
        trace.set_tracer_provider(_provider)
    return _provider


def setup_tracing(service_name="triage-agent", service_version=None, path=None):
    """Write spans to a JSON-lines file. Call once at startup. Returns the file path."""
    _ensure_provider(service_name, service_version)
    path = Path(path or os.environ.get("TRACES_FILE") or DEFAULT_TRACES_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = open(path, "a", encoding="utf-8", buffering=1)
    _router.target = ConsoleSpanExporter(out=out, formatter=lambda s: s.to_json(indent=None) + "\n")
    return path


@contextmanager
def capture_spans(service_name="triage-agent", service_version=None):
    """For tests: collect spans in memory instead of the file, then restore."""
    _ensure_provider(service_name, service_version)
    memory = InMemorySpanExporter()
    previous, _router.target = _router.target, memory
    try:
        yield memory
    finally:
        _router.target = previous
