"""One real round trip to Gemini through GeminiAdapter, to check your key and model work.

    python scripts/smoke_gemini.py

Reads GEMINI_API_KEY and GEMINI_MODEL from .env (or the environment). Does not need the
mock API running. Prints only the parsed responses, never the key.
"""
from _smoke import run


def make_adapter():
    from adapters.gemini import GeminiAdapter
    return GeminiAdapter()


if __name__ == "__main__":
    run(make_adapter, "GEMINI_API_KEY")
