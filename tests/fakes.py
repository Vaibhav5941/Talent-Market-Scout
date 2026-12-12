"""Fake chat model that behaves like a LangChain model (SYNTHETIC responses)."""
from __future__ import annotations

from langchain_core.messages import AIMessage


class _Structured:
    def __init__(self, model, schema):
        self.model, self.schema = model, schema

    def invoke(self, prompt):
        value = self.model.structured_outputs.get(self.schema.__name__)
        if isinstance(value, Exception):
            raise value
        return value


class FakeChatModel:
    def __init__(self, tool_calls=None, structured_outputs=None, fail_tools=False):
        self.tool_calls = tool_calls or []
        self.structured_outputs = structured_outputs or {}
        self.fail_tools = fail_tools
        self.bound_tools = []
        self.turns = 0

    def with_structured_output(self, schema):
        return _Structured(self, schema)

    def bind_tools(self, tools):
        self.bound_tools = tools
        return self

    def invoke(self, messages):
        if self.fail_tools:
            raise RuntimeError("model unavailable")
        self.turns += 1
        if self.turns > 1:
            return AIMessage(content="done")
        calls = [{"name": "search_jobs", "args": args, "id": f"call-{i}", "type": "tool_call"}
                 for i, args in enumerate(self.tool_calls)]
        return AIMessage(content="", tool_calls=calls)
