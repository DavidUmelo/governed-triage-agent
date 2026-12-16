"""Shared code for the smoke scripts: one real two-turn round trip through an adapter.

Does not need the mock API running: the "tool result" comes straight from the fixture
file. Prints only the parsed responses, never the key, headers, or raw request.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load_dotenv(path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def show(label, r):
    print(f"--- {label}")
    print(f"text:       {r.text!r}")
    for c in r.tool_calls:
        print(f"tool call:  {c.name}({json.dumps(c.arguments)})  id={c.id!r}")
    print(f"usage:      input={r.usage.input_tokens} output={r.usage.output_tokens}")


def round_trip(llm):
    tools = [{
        "name": "get_ticket",
        "description": "Fetch a support ticket by ID.",
        "parameters": {"type": "object", "properties": {"ticket_id": {"type": "string"}},
                       "required": ["ticket_id"]},
    }]
    messages = [
        {"role": "system", "content": "You triage support tickets. Use tools to read tickets. "
                                      "When done, reply with a one-sentence triage summary."},
        {"role": "user", "content": "Triage ticket TCK-1001."},
    ]

    print(f"model: {llm.model}")
    first = llm.complete(messages, tools)
    show("turn 1 (expect a get_ticket call)", first)
    if not first.tool_calls:
        print("FAIL: no tool call on turn 1")
        return 1

    ticket = json.loads((ROOT / "mock_api/fixtures/tickets.json").read_text())["TCK-1001"]
    messages.append({"role": "assistant", "content": first.text,
                     "tool_calls": first.tool_calls, "raw": first.raw})
    for c in first.tool_calls:
        messages.append({"role": "tool", "tool_call_id": c.id, "name": c.name,
                         "content": json.dumps(ticket)})
    second = llm.complete(messages, tools)
    show("turn 2 (expect a text summary)", second)
    print("OK" if second.text else "CHECK: no text on turn 2")
    return 0


def run(make_adapter, key_env):
    """Load .env, build the adapter, run the round trip; keep the key out of any error printed."""
    try:
        load_dotenv(ROOT / ".env")
        sys.exit(round_trip(make_adapter()))
    except Exception as e:
        msg = f"{type(e).__name__}: {e}"
        key = os.environ.get(key_env, "")
        if len(key) > 8:
            msg = msg.replace(key, "[REDACTED]")
        print(f"ERROR {msg}")
        sys.exit(1)
