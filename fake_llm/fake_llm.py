"""A deterministic stand-in for a model, so tests need no API key and cost nothing.

A FakeLLM implements `LLMClient` (see `llm_client/`). It replays a fixed list of
responses in order and records every request it received in `.requests`, so tests can
assert on exactly what the "model" was shown (for example, that a secret never reached it).
"""
from llm_client import LLMResponse


class FakeLLM:
    def __init__(self, responses: list[LLMResponse], repeat_last: bool = False):
        self._responses = list(responses)
        self._repeat_last = repeat_last
        self._i = 0
        self.requests: list[dict] = []

    def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        self.requests.append({"messages": messages, "tools": tools})
        if self._i < len(self._responses):
            resp = self._responses[self._i]
            self._i += 1
            return resp
        if self._repeat_last and self._responses:
            return self._responses[-1]
        raise AssertionError("FakeLLM ran out of scripted responses")
