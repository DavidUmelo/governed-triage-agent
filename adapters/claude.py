"""Claude adapter: implements LLMClient using the Anthropic SDK (Messages API).

    from adapters.claude import ClaudeAdapter
    llm = ClaudeAdapter()          # reads ANTHROPIC_API_KEY and ANTHROPIC_MODEL from the environment

One complete() call is one Messages API request. The agent loop stays yours: the
adapter never runs tools. Provided as a starting point. Change it or replace it.
"""
import os

from llm_client import LLMResponse, ToolCall, Usage

_UNSET = {"", "null", "none", "changeme"}
MAX_TOKENS = 16000


class ModelRefused(RuntimeError):
    """Claude declined the request (stop_reason "refusal"). Your agent decides what to do."""


def _env(name):
    value = os.environ.get(name, "").strip()
    return None if value.lower() in _UNSET else value


class ClaudeAdapter:
    def __init__(self, model=None, api_key=None, client=None, max_tokens=MAX_TOKENS):
        self.model = model or _env("ANTHROPIC_MODEL")
        if not self.model:
            raise RuntimeError("ANTHROPIC_MODEL is not set (see .env.example).")
        if client is None:
            key = api_key or _env("ANTHROPIC_API_KEY")
            if not key:
                raise RuntimeError("ANTHROPIC_API_KEY is not set (see .env.example).")
            import anthropic
            client = anthropic.Anthropic(api_key=key)
        self._client = client
        self.max_tokens = max_tokens

    def complete(self, messages, tools):
        system, msgs = _to_messages(messages)
        kwargs = {"model": self.model, "max_tokens": self.max_tokens, "messages": msgs}
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = [
                {"name": t["name"], "description": t.get("description", ""),
                 "input_schema": t.get("parameters", {"type": "object", "properties": {}})}
                for t in tools
            ]
        resp = self._client.messages.create(**kwargs)
        return _to_llm_response(resp)


def _to_messages(messages):
    system = None
    out = []
    for m in messages:
        role = m["role"]
        if role == "system":
            system = m["content"]
        elif role == "user":
            out.append({"role": "user", "content": m["content"]})
        elif role == "assistant":
            if m.get("raw") is not None:
                # Replay exactly what Claude sent, including thinking blocks and their signatures.
                out.append({"role": "assistant", "content": m["raw"]})
                continue
            content = [{"type": "text", "text": m["content"]}] if m.get("content") else []
            content += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
                        for c in m.get("tool_calls", [])]
            out.append({"role": "assistant", "content": content})
        elif role == "tool":
            block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
            # All results for one assistant turn go back in a single user message.
            last = out[-1] if out else None
            if (last and last["role"] == "user" and isinstance(last["content"], list)
                    and last["content"] and last["content"][0].get("type") == "tool_result"):
                last["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        else:
            raise ValueError(f"unknown message role: {role}")
    return system, out


def _to_llm_response(resp):
    if resp.stop_reason == "refusal":
        category = getattr(resp.stop_details, "category", None) if resp.stop_details else None
        raise ModelRefused(f"model refused the request (category: {category})")
    text = "".join(b.text for b in resp.content if b.type == "text")
    calls = [ToolCall(name=b.name, arguments=dict(b.input or {}), id=b.id)
             for b in resp.content if b.type == "tool_use"]
    u = resp.usage
    # input_tokens counts only uncached input; add cache reads and writes for the full prompt size.
    input_tokens = (u.input_tokens or 0) + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)
    return LLMResponse(text=text, tool_calls=calls,
                       usage=Usage(input_tokens=input_tokens, output_tokens=u.output_tokens or 0),
                       raw=resp.content)
