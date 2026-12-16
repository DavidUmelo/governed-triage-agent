"""One real round trip to Claude through ClaudeAdapter, to check your key and model work.

    python scripts/smoke_claude.py

Reads ANTHROPIC_API_KEY and ANTHROPIC_MODEL from .env (or the environment). Does not
need the mock API running. Prints only the parsed responses, never the key.
"""
from _smoke import run


def make_adapter():
    from adapters.claude import ClaudeAdapter
    return ClaudeAdapter()


if __name__ == "__main__":
    run(make_adapter, "ANTHROPIC_API_KEY")
