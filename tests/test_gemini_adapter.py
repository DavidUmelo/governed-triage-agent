"""Tests for adapters/gemini.py with a mocked client: no network, no key."""
import pytest

types = pytest.importorskip("google.genai.types")

from adapters.gemini import GeminiAdapter
from llm_client import ToolCall

TOOLS = [{"name": "get_ticket", "description": "Fetch a ticket.",
          "parameters": {"type": "object", "properties": {"ticket_id": {"type": "string"}}}}]


class FakeModels:
    def __init__(self, response):
        self.response, self.calls = response, []

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self.response


class FakeClient:
    def __init__(self, response):
        self.models = FakeModels(response)


def response(parts, prompt=12, out=3):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=parts))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=prompt, candidates_token_count=out),
    )


def call_part(sig=None):
    return types.Part(function_call=types.FunctionCall(id="c1", name="get_ticket",
                                                       args={"ticket_id": "TCK-1001"}),
                      thought_signature=sig)


def test_parses_tool_call_usage_and_keeps_raw():
    client = FakeClient(response([call_part()]))
    r = GeminiAdapter(model="m", client=client).complete([{"role": "user", "content": "hi"}], TOOLS)
    assert r.tool_calls == [ToolCall(name="get_ticket", arguments={"ticket_id": "TCK-1001"}, id="c1")]
    assert (r.usage.input_tokens, r.usage.output_tokens) == (12, 3)
    assert r.raw.parts[0].function_call.name == "get_ticket"


def test_parses_text_and_skips_thoughts():
    parts = [types.Part(text="thinking...", thought=True), types.Part(text="Summary.")]
    r = GeminiAdapter(model="m", client=FakeClient(response(parts))).complete(
        [{"role": "user", "content": "hi"}], TOOLS)
    assert r.text == "Summary." and r.tool_calls == []


def test_builds_request_and_replays_raw_with_signature():
    raw = types.Content(role="model", parts=[call_part(sig=b"sig")])
    client = FakeClient(response([types.Part(text="done")]))
    GeminiAdapter(model="m", client=client).complete([
        {"role": "system", "content": "be useful"},
        {"role": "user", "content": "Triage TCK-1001"},
        {"role": "assistant", "content": "", "tool_calls": [], "raw": raw},
        {"role": "tool", "tool_call_id": "c1", "name": "get_ticket", "content": "{...}"},
        {"role": "tool", "tool_call_id": "c2", "name": "get_ticket", "content": "{...}"},
    ], TOOLS)
    sent = client.models.calls[0]
    assert sent["model"] == "m"
    assert sent["config"].system_instruction == "be useful"
    assert sent["config"].automatic_function_calling.disable is True
    assert sent["config"].tools[0].function_declarations[0].name == "get_ticket"
    user, model, results = sent["contents"]
    assert model is raw and model.parts[0].thought_signature == b"sig"
    assert [p.function_response.id for p in results.parts] == ["c1", "c2"]


def test_rebuilds_assistant_turn_when_no_raw():
    client = FakeClient(response([types.Part(text="ok")]))
    GeminiAdapter(model="m", client=client).complete([
        {"role": "user", "content": "x"},
        {"role": "assistant", "content": "", "tool_calls": [ToolCall("get_ticket", {"ticket_id": "T"}, "c9")]},
    ], TOOLS)
    model = client.models.calls[0]["contents"][1]
    assert model.role == "model" and model.parts[0].function_call.id == "c9"


@pytest.mark.parametrize("value", ["", "null", "None"])
def test_missing_key_or_model_is_a_clear_error(monkeypatch, value):
    monkeypatch.setenv("GEMINI_MODEL", "m")
    monkeypatch.setenv("GEMINI_API_KEY", value)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiAdapter()
    monkeypatch.setenv("GEMINI_MODEL", value)
    with pytest.raises(RuntimeError, match="GEMINI_MODEL"):
        GeminiAdapter(client=object())
