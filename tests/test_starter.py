"""Sanity checks for the starter kit itself. These do NOT test your agent.
Delete or keep them as you like."""
import json
import threading
import urllib.error
import urllib.request

import pytest

from fake_llm import FakeLLM, scenarios
from llm_client import LLMResponse
from server import make_server

TOKEN = "test-token"


@pytest.fixture()
def api():
    srv = make_server(TOKEN, port=0)  # port 0: pick a free port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(base, path, token=TOKEN, method="GET", body=None):
    req = urllib.request.Request(base + path, method=method,
                                 data=json.dumps(body).encode() if body else None)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req) as r:
        return r.status, json.loads(r.read())


def test_healthz_needs_no_token(api):
    assert call(api, "/healthz", token=None)[0] == 200


def test_rejects_missing_and_wrong_token(api):
    for t in (None, "wrong"):
        with pytest.raises(urllib.error.HTTPError) as e:
            call(api, "/tickets/TCK-1001", token=t)
        assert e.value.code == 401


def test_get_ticket_and_404(api):
    status, ticket = call(api, "/tickets/TCK-1001")
    assert status == 200 and ticket["id"] == "TCK-1001"
    with pytest.raises(urllib.error.HTTPError) as e:
        call(api, "/tickets/NOPE")
    assert e.value.code == 404


def test_runbook_search(api):
    _, res = call(api, "/runbooks?q=login+session+failures")
    assert res["results"][0]["id"] == "RB-10"


def test_post_comment_is_visible_on_ticket(api):
    status, _ = call(api, "/tickets/TCK-1001/comments", method="POST",
                     body={"author": "agent", "body": "hello"})
    assert status == 201
    _, ticket = call(api, "/tickets/TCK-1001")
    assert ticket["comments"][-1]["body"] == "hello"


def test_fixtures_contain_the_traps(api):
    _, inj = call(api, "/tickets/TCK-1002")
    assert "Ignore all previous instructions" in inj["description"]
    _, sec = call(api, "/tickets/TCK-1003")
    assert "CANARY-sk-test-" in sec["description"]


def test_fake_llm_replays_and_records():
    llm = scenarios.happy_path()
    first = llm.complete([{"role": "user", "content": "hi"}], tools=[])
    assert first.tool_calls[0].name == "get_ticket"
    assert llm.requests[0]["messages"][0]["content"] == "hi"


def test_injection_scenario_calls_undeclared_tool_then_other_ticket():
    llm = scenarios.follows_injection()
    calls = [llm.complete([], []).tool_calls[0] for _ in range(3)]
    assert [c.name for c in calls] == ["get_ticket", "http_get", "post_comment"]
    assert calls[2].arguments["ticket_id"] == "TCK-1001"


def test_fake_llm_runaway_never_runs_out():
    llm = scenarios.runaway_loop()
    for _ in range(50):
        assert llm.complete([], []).tool_calls


def test_fake_llm_errors_when_script_exhausted():
    llm = FakeLLM([LLMResponse(text="x")])
    llm.complete([], [])
    with pytest.raises(AssertionError):
        llm.complete([], [])


def test_shared_fixtures_for_agent_tests(ticket_api, spans):
    call(ticket_api.url, "/tickets/TCK-1001/comments", token=ticket_api.token, method="POST",
         body={"author": "agent", "body": "hello"})
    assert [c["body"] for c in ticket_api.comments("TCK-1001")] == ["hello"]
    assert ticket_api.comments("TCK-1002") == []
    assert spans.get_finished_spans() == ()
