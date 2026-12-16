"""The interface between your agent and a model. Provider-neutral on purpose.

Your agent talks to an `LLMClient`. In tests you pass a `FakeLLM` (see `fake_llm/`); in
real runs you pass an adapter (see `adapters/`). Feel free to change these types if
your design needs it.
"""
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = ""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    # The provider's original message, if any. Real adapters set it; the fake does not.
    # Pass it back unchanged (see the "assistant" message below). Some providers,
    # including Gemini and Claude, reject the next turn or lose the model's reasoning
    # if it is rebuilt instead.
    raw: Any = None


class LLMClient(Protocol):
    def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        """Ask the model for its next step. Return tool_calls to run, or final text.

        messages, in order:
          {"role": "system", "content": str}                      optional, first
          {"role": "user", "content": str}
          {"role": "assistant", "content": str,                   what the model said
           "tool_calls": [ToolCall, ...], "raw": LLMResponse.raw}
          {"role": "tool", "tool_call_id": str, "name": str,      one per tool call
           "content": str}                                        the (redacted) result

        tools:
          [{"name": str, "description": str, "parameters": <JSON Schema object>}, ...]
        """
        ...
