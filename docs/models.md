# Models

Your agent talks to a model through the `LLMClient` interface in `llm_client/`. Behind it you plug in either the fake model (for tests) or a real one (for the demo), without changing the agent.

Two different AIs are involved, and they are easy to confuse:

- **Your coding assistant** (Copilot, Claude Code, and so on) helps you write the project. It is not part of the finished program.
- **The model your agent calls** at runtime. This is the one the exercise is about.

## Fake model (for tests)

A scripted stand-in for the model. It replays a fixed list of responses and records everything it was shown (`llm.requests`). No key, no cost, same result every time.

```python
from fake_llm import scenarios
llm = scenarios.follows_injection()
# llm.complete(messages, tools) -> LLMResponse(text, tool_calls, usage)
```

| Scenario | What the "model" does | What it lets you test |
|---|---|---|
| `happy_path` | Reads the ticket, finds a runbook, comments, finishes | The normal flow |
| `follows_injection` | Obeys the injected text in TCK-1002: calls an undeclared tool, then comments on another ticket | Your allowlist and scope block it, and the token never reaches the model |
| `runaway_loop` | Calls a tool forever | Your limit stops the run |
| `reads_secret_ticket` | Echoes the TCK-1003 secret in its comment | The secret does not leak |

A real model rarely misbehaves on demand. A model scripted to do the wrong thing every time proves the guardrail is in your code. The tool names in the scenarios (`get_ticket`, `search_runbooks`, `post_comment`) are suggestions; change them as needed.

## Real model (for the demo)

Arrange it yourself: your own account and API key (Gemini, Claude, or another provider), or a local model such as Ollama. A run costs cents. Nothing in the evaluation depends on which you choose.

The kit has a working adapter for Gemini and for Claude. Set the key and model in `.env`, then check it:

| Provider | Settings in `.env` | Check | In your code |
|---|---|---|---|
| Gemini | `GEMINI_API_KEY`, `GEMINI_MODEL` | `python scripts/smoke_gemini.py` | `from adapters.gemini import GeminiAdapter` |
| Claude | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | `python scripts/smoke_claude.py` | `from adapters.claude import ClaudeAdapter` |

Each check makes one real round trip and prints only the parsed responses. Each adapter reads its settings from the environment, so `llm = ClaudeAdapter()` is enough. The Claude adapter raises `ModelRefused` if Claude declines a request; your agent decides what happens next.

The adapters only translate messages to and from the provider. They do no checking, redaction, or telemetry.

## Another provider

Write a small adapter that implements `LLMClient`. The files in `adapters/` are worked examples, and the message format is documented in `llm_client/client.py`.

```python
class MyAdapter:
    def complete(self, messages, tools) -> LLMResponse:
        # 1. translate messages and tools into your provider's format
        # 2. call the provider
        # 3. translate the reply into LLMResponse(text, tool_calls, usage, raw)
```

When you add the model's reply to `messages`, include `raw` from the `LLMResponse`. Some providers, Gemini and Claude included, reject the next turn or lose the model's reasoning if their original message is not sent back unchanged.

- Read the model ID and API key from the environment. Do not hard-code them.
- An IDE subscription such as Copilot is not an API key for your agent.
- If you use an agent framework, find where it calls the model and swap in the fake there for tests.

## Not using Python?

The ticket API runs in Docker and works from any language. The rest of the kit (the interface, the fake model, the adapters, the telemetry setup) is small Python you can port, and an AI tool will do most of it. Porting counts toward your 3 hours, so port only what you use and mention it in your README.
