# Governed Triage Agent

- **Run the agent**
  - Requires Docker Desktop and an Anthropic API key with API access enabled.
  - If you do not already have `.env`, copy `.env.example` to `.env`.
  - Set `ANTHROPIC_API_KEY` in `.env`. Set `ANTHROPIC_MODEL` to a model available to your account.
  - Run one ticket: `docker compose run --build --rm agent TCK-1001`
  - The ticket API starts as a dependency. Its local-only endpoint is `http://localhost:8080`.
  - Traces are written to `traces/traces.jsonl`; on PowerShell, watch them with `Get-Content .\traces\traces.jsonl -Wait`.
  - The API key is passed to the container at runtime. `.env` is excluded from the Docker build context and ignored by Git.

- **Run tests**
  - Install dependencies: `python -m pip install -r requirements.txt`
  - Run the suite: `python -m pytest -q`
  - Agent safety tests use the fake model and do not call Claude.

- **Key decisions and cuts**
  - Use a small, hand-written tool loop so policy decisions are visible and enforced in ordinary code.
  - Use an allowlist, strict argument checks, and a per-run ticket scope; the model cannot add tools or switch tickets.
  - Keep the ticket API token in the API request layer. Redact common secret patterns from model-visible data and comments.
  - Record tool decisions, reasons, durations, token counts, and stop reasons without adding ticket contents or tool arguments to telemetry.
  - Bound tool calls, reported token use, API response size, comment length, and request time.
  - Use Claude for the demo and the fake model for tests. Gemini runtime support and its dependency were cut to keep this submission focused on the selected provider.
  - Secret detection uses common patterns and is not exhaustive. A production system should add a dedicated secret scanner and tighter network egress controls.
  - The local mock API is in-memory and intended only for this exercise; retries, durable state, approval workflows, and Kubernetes deployment are out of scope.

- **AI usage**
  - Used Copilot assistance to review the starter kit, draft the agent and tests, and explain implementation choices.
  - An early draft required a runbook search before comments. The provided secret-test scenario comments immediately after reading the ticket; the focused test exposed the mismatch, so the extra restriction was removed and the suite rerun.
  - Installing the starter requirements initially failed because the package index did not provide the pinned `google-genai==3.6.1`. Since Claude was selected, that dependency was removed; the Gemini adapter test is skipped when its optional package is absent.
