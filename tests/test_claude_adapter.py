"""Tests for adapters/claude.py: no network, no key.

The real Anthropic SDK client runs against a fake HTTP transport, so the tests also
check that the SDK accepts the request the adapter builds and parses the reply.
"""
import json

import pytest

anthropic = pytest.importorskip("anthropic")
httpx2 = pytest.importorskip("httpx2")

from adapters.claude import ClaudeAdapter, ModelRefused
from llm_client import ToolCall

TOOLS = [{"name": "get_ticket", "description": "Fetch a ticket.",
          "parameters": {"type": "object", "properties": {"ticket_id": {"type": "string"}}}}]


def reply(content, stop_reason="end_turn", stop_details=None, **usage):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "m",
        "content": content, "stop_reason": stop_reason, "stop_sequence": None,
        "stop_details": stop_details,
        "usage": {"input_tokens": 12, "output_tokens": 3, **usage},
    }


def adapter_with(*replies):
    """A ClaudeAdapter on a real SDK client whose HTTP calls return `replies` in order."""
    sent, queue = [], list(replies)

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=queue.pop(0))

    client = anthropic.Anthropic(
        api_key="test-key", max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))
    return ClaudeAdapter(model="m", client=client), sent


TOOL_USE = {"type": "tool_use", "id": "toolu_1", "name": "get_ticket", "input": {"ticket_id": "TCK-1001"}}
THINKING = {"type": "thinking", "thinking": "", "signature": "sig-abc"}


def test_parses_tool_call_usage_and_keeps_raw():
    llm, _ = adapter_with(reply([THINKING, TOOL_USE], stop_reason="tool_use",
                                cache_read_input_tokens=100))
    r = llm.complete([{"role": "user", "content": "hi"}], TOOLS)
    assert r.tool_calls == [ToolCall(name="get_ticket", arguments={"ticket_id": "TCK-1001"}, id="toolu_1")]
    assert (r.usage.input_tokens, r.usage.output_tokens) == (112, 3)
    assert [b.type for b in r.raw] == ["thinking", "tool_use"]


def test_parses_text_and_skips_thinking():
    llm, _ = adapter_with(reply([THINKING, {"type": "text", "text": "Summary."}]))
    r = llm.complete([{"role": "user", "content": "hi"}], TOOLS)
    assert r.text == "Summary." and r.tool_calls == []


def test_builds_request_and_replays_raw():
    llm, sent = adapter_with(reply([THINKING, TOOL_USE], stop_reason="tool_use"),
                             reply([{"type": "text", "text": "done"}]))
    messages = [{"role": "system", "content": "be useful"},
                {"role": "user", "content": "Triage TCK-1001"}]
    first = llm.complete(messages, TOOLS)
    messages.append({"role": "assistant", "content": first.text,
                     "tool_calls": first.tool_calls, "raw": first.raw})
    messages += [{"role": "tool", "tool_call_id": "toolu_1", "name": "get_ticket", "content": "{...}"},
                 {"role": "tool", "tool_call_id": "toolu_2", "name": "get_ticket", "content": "{...}"}]
    llm.complete(messages, TOOLS)

    body = sent[1]
    assert body["model"] == "m" and body["system"] == "be useful"
    assert body["tools"][0]["name"] == "get_ticket" and "input_schema" in body["tools"][0]
    user, assistant, results = body["messages"]
    assert assistant["content"][0] == THINKING          # thinking block sent back unchanged
    assert assistant["content"][1]["id"] == "toolu_1"
    assert results["role"] == "user"
    assert [b["tool_use_id"] for b in results["content"]] == ["toolu_1", "toolu_2"]


def test_rebuilds_assistant_turn_when_no_raw():
    llm, sent = adapter_with(reply([{"type": "text", "text": "ok"}]))
    llm.complete([
        {"role": "user", "content": "x"},
        {"role": "assistant", "content": "", "tool_calls": [ToolCall("get_ticket", {"ticket_id": "T"}, "toolu_9")]},
        {"role": "tool", "tool_call_id": "toolu_9", "name": "get_ticket", "content": "{}"},
    ], TOOLS)
    assistant = sent[0]["messages"][1]
    assert assistant["content"] == [{"type": "tool_use", "id": "toolu_9", "name": "get_ticket",
                                     "input": {"ticket_id": "T"}}]


def test_refusal_raises():
    llm, _ = adapter_with(reply([], stop_reason="refusal",
                                stop_details={"type": "refusal", "category": "cyber", "explanation": None}))
    with pytest.raises(ModelRefused, match="cyber"):
        llm.complete([{"role": "user", "content": "x"}], TOOLS)


@pytest.mark.parametrize("value", ["", "null", "None"])
def test_missing_key_or_model_is_a_clear_error(monkeypatch, value):
    monkeypatch.setenv("ANTHROPIC_MODEL", "m")
    monkeypatch.setenv("ANTHROPIC_API_KEY", value)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        ClaudeAdapter()
    monkeypatch.setenv("ANTHROPIC_MODEL", value)
    with pytest.raises(RuntimeError, match="ANTHROPIC_MODEL"):
        ClaudeAdapter(client=object())
