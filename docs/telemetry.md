# Telemetry

OpenTelemetry tracing is set up in `telemetry/`. Call `setup_tracing()` once when the agent starts, then create spans the usual OpenTelemetry way:

```python
from opentelemetry import trace
from telemetry import setup_tracing

setup_tracing(service_name="triage-agent", service_version="0.1.0")
tracer = trace.get_tracer("triage-agent")

with tracer.start_as_current_span("tool_call") as span:
    span.set_attribute("tool.name", "get_ticket")
```

Each finished span is written as one JSON line to `TRACES_FILE` (default `traces/traces.jsonl`). Watch a run live from another terminal:

```bash
tail -f traces/traces.jsonl
```

Everything you put in a span is written to the file as-is.

## In tests

The `spans` fixture in `tests/conftest.py` collects spans in memory instead of the file. Outside pytest, use `capture_spans()` directly:

```python
from telemetry import capture_spans

with capture_spans() as spans:
    run_agent(...)
names = [s.name for s in spans.get_finished_spans()]
```
