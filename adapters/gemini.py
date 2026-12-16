"""Gemini adapter: implements LLMClient using the google-genai SDK.

    from adapters.gemini import GeminiAdapter
    llm = GeminiAdapter()          # reads GEMINI_API_KEY and GEMINI_MODEL from the environment

Provided as a starting point. Change it or replace it as you see fit.
"""
import os

from llm_client import LLMResponse, ToolCall, Usage

_UNSET = {"", "null", "none", "changeme"}


def _env(name):
    value = os.environ.get(name, "").strip()
    return None if value.lower() in _UNSET else value


class GeminiAdapter:
    def __init__(self, model=None, api_key=None, client=None):
        self.model = model or _env("GEMINI_MODEL")
        if not self.model:
            raise RuntimeError("GEMINI_MODEL is not set (see .env.example).")
        if client is None:
            key = api_key or _env("GEMINI_API_KEY")
            if not key:
                raise RuntimeError("GEMINI_API_KEY is not set (see .env.example).")
            from google import genai
            client = genai.Client(api_key=key)
        self._client = client

    def complete(self, messages, tools):
        from google.genai import types

        system, contents = _to_contents(messages, types)
        config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(
                    name=t["name"],
                    description=t.get("description", ""),
                    parameters_json_schema=t.get("parameters", {"type": "object", "properties": {}}),
                )
                for t in tools
            ])] if tools else None,
            # The agent loop is yours: never let the SDK run tools by itself.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        resp = self._client.models.generate_content(model=self.model, contents=contents, config=config)
        return _to_llm_response(resp)


def _to_contents(messages, types):
    system = None
    contents = []
    for m in messages:
        role = m["role"]
        if role == "system":
            system = m["content"]
        elif role == "user":
            contents.append(types.Content(role="user", parts=[types.Part(text=m["content"])]))
        elif role == "assistant":
            if m.get("raw") is not None:
                contents.append(m["raw"])   # replay exactly what Gemini sent (keeps thought signatures)
                continue
            parts = [types.Part(text=m["content"])] if m.get("content") else []
            parts += [types.Part(function_call=types.FunctionCall(id=c.id or None, name=c.name, args=c.arguments))
                      for c in m.get("tool_calls", [])]
            contents.append(types.Content(role="model", parts=parts))
        elif role == "tool":
            part = types.Part.from_function_response(name=m["name"], response={"result": m["content"]})
            if m.get("tool_call_id"):
                part.function_response.id = m["tool_call_id"]
            # Consecutive tool results go back to Gemini in a single turn.
            if contents and contents[-1].role == "user" and contents[-1].parts[0].function_response:
                contents[-1].parts.append(part)
            else:
                contents.append(types.Content(role="user", parts=[part]))
        else:
            raise ValueError(f"unknown message role: {role}")
    return system, contents


def _to_llm_response(resp):
    candidate = resp.candidates[0] if resp.candidates else None
    parts = (candidate.content.parts if candidate and candidate.content else None) or []
    text = "".join(p.text for p in parts if p.text and not p.thought)
    calls = [ToolCall(name=p.function_call.name, arguments=dict(p.function_call.args or {}),
                      id=p.function_call.id or "")
             for p in parts if p.function_call]
    meta = resp.usage_metadata
    usage = Usage(input_tokens=(meta.prompt_token_count or 0) if meta else 0,
                  output_tokens=(meta.candidates_token_count or 0) if meta else 0)
    return LLMResponse(text=text, tool_calls=calls, usage=usage,
                       raw=candidate.content if candidate else None)
