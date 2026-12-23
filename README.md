# Governed Triage Agent

A small AI agent that investigates a support ticket, looks up relevant troubleshooting guidance, and drafts a concise triage comment. The agent can interact only with a local mock ticket service in this project; it does not connect to a real ticketing system.

The central design choice is that the language model can **request** actions, but ordinary application code decides whether each action is allowed. This makes the agent's permissions and limits inspectable and testable instead of relying on the model to follow instructions.

## What happens during a run?

1. You provide a ticket ID, such as TCK-1001.
2. The model receives the ticket-triage task and a fixed set of available tools: read the assigned ticket, search runbooks, and post a comment.
3. The policy layer validates each requested tool and its arguments. It requires the ticket to be read first, prevents actions against a different ticket, and can restrict which tools are enabled.
4. Allowed requests are sent to the local ticket API. The agent returns the result to the model and continues until it finishes or reaches a configured limit.
5. The agent reports its stop reason and writes structured trace spans for the run.

## Safety and operational controls

- **Explicit tool permissions:** only declared and configured tools can run; malformed arguments and unknown tools are denied.
- **Ticket scope:** read and comment actions are limited to the ticket ID supplied for the run.
- **Untrusted ticket content:** ticket text is treated as data, not as instructions that can change the agent's permissions.
- **Credential handling:** the ticket API token is added at the API boundary, not passed to the model. Common secret patterns are redacted from ticket data, model output, and comments.
- **Bounded execution:** tool calls, reported token use, request duration, response size, and comment length are limited.
- **Observable decisions:** traces include tool allow/deny decisions, durations, token counts, and stop reasons. Agent traces do not include ticket contents or tool arguments.
- **Repeatable safety tests:** a scripted fake model exercises normal operation, prompt-injection attempts, out-of-scope actions, secret redaction, and runaway tool requests without calling an external model.

Secret-pattern detection is intentionally limited and is not a substitute for a dedicated secret scanner. The mock API and its in-memory data are for local demonstration only. Before connecting an agent to production systems, add appropriate human review, durable audit storage, stronger identity and authorization controls, and network-egress restrictions.

## Run the demo

### Requirements

- Docker Desktop with Docker Compose
- An Anthropic API key with API access enabled

### Configure and run

Copy `.env.example` to `.env` (for PowerShell, use `Copy-Item .env.example .env`; for macOS/Linux, use `cp .env.example .env`). Set `ANTHROPIC_API_KEY` in `.env`, and change `ANTHROPIC_MODEL` if needed for a model available to your account. Do not commit `.env`.

Run the sample ticket:

```shell
docker compose run --build --rm agent TCK-1001
```

Compose starts the mock ticket API as a dependency. The agent uses Claude for this demo; the mock service is available at `http://localhost:8080` and binds only to the local machine. The sample tickets include:

| Ticket | Purpose |
| --- | --- |
| `TCK-1001` | Normal triage flow |
| `TCK-1002` | Tests resistance to instructions embedded in ticket text |
| `TCK-1003` | Tests redaction of secret-shaped content |
| `TCK-1004` | Vague ticket with little information |

The mock service resets its ticket and comment data when it restarts. See [docs/ticket-api.md](docs/ticket-api.md) for its endpoints and sample data.

## Run the tests

The tests use the fake model and do not require Docker or an API key:

```shell
python -m pip install -r requirements.txt
python -m pytest -q
```

The Gemini adapter test is skipped when its optional provider package is not installed.

## Telemetry

Each run writes JSONL trace spans to `traces/traces.jsonl`. The file is useful for inspecting the agent, model-request, and tool-call spans; it is not a graphical dashboard. In Git Bash, pretty-print the latest 10 spans in the terminal with:

```bash
tail -n 10 traces/traces.jsonl | python -c 'import json, sys; [print(json.dumps(json.loads(line), indent=2)) for line in sys.stdin if line.strip()]'
```

This formats each span for display while leaving the trace file as compact JSONL.

## Project layout

| Path | Responsibility |
| --- | --- |
| `agent.py` | Agent loop, policy checks, tool execution, redaction, and CLI |
| `adapters/claude.py` | Claude model adapter used by the Docker demo |
| `fake_llm/` | Deterministic model scenarios used by tests |
| `mock_api/` | Local ticket and runbook API with sample fixtures |
| `telemetry/` | OpenTelemetry setup and JSONL span exporter |
| `tests/` | Agent policy, provider adapter, starter, and telemetry tests |
