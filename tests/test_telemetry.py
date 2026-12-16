"""Tests for telemetry/: the file exporter and the in-memory capture used in tests."""
import json

from opentelemetry import trace

from telemetry import capture_spans, setup_tracing

tracer = trace.get_tracer("test")


def test_spans_go_to_the_file_one_json_line_each(tmp_path):
    path = setup_tracing(path=tmp_path / "t" / "traces.jsonl")
    with tracer.start_as_current_span("run") as span:
        span.set_attribute("ticket.id", "TCK-1001")
        with tracer.start_as_current_span("tool_call"):
            pass
    lines = path.read_text().splitlines()
    assert [json.loads(line)["name"] for line in lines] == ["tool_call", "run"]
    run = json.loads(lines[1])
    assert run["attributes"]["ticket.id"] == "TCK-1001"
    assert run["resource"]["attributes"]["service.name"]


def test_capture_spans_keeps_them_out_of_the_file(tmp_path):
    path = setup_tracing(path=tmp_path / "traces.jsonl")
    with capture_spans() as spans:
        with tracer.start_as_current_span("captured"):
            pass
    assert [s.name for s in spans.get_finished_spans()] == ["captured"]
    assert path.read_text() == ""
    with tracer.start_as_current_span("after"):        # back to the file afterwards
        pass
    assert json.loads(path.read_text())["name"] == "after"


def test_each_capture_starts_empty():
    with capture_spans() as first:
        with tracer.start_as_current_span("one"):
            pass
    with capture_spans() as second:
        pass
    assert len(first.get_finished_spans()) == 1 and second.get_finished_spans() == ()
