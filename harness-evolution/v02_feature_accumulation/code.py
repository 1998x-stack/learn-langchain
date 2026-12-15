"""Inline extensions: role-specific context, tool exposure, retry, logical audit.

The old budget counts logical steps. This version makes no promise about a
separate physical request budget. The new requirement arrives in V03.
"""
from typing import Callable
from copy import deepcopy
from fixture import BudgetExceeded, ProtocolError, TransientFailure


def run(model: Callable, lookup: Callable, question: str, audit: list[str], *,
        role: str = "reader", max_steps: int = 3) -> str:
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("positive step limit required")
    messages = [{"role": "user", "content": question}]
    seen: set[str] = set()
    for step in range(max_steps):
        visible = ("lookup",) if role == "reader" else ()
        request = [{"role": "system", "content": "Use only exposed tools."}] + deepcopy(messages)
        audit.append("logical_model_start")
        try:
            response = model(deepcopy(request), visible)
        except TransientFailure:
            audit.append("retry")
            response = model(deepcopy(request), visible)
        audit.append("logical_model_end")
        if set(response) == {"content"} and isinstance(response["content"], str):
            return response["content"]
        if set(response) != {"tool_call"} or not isinstance(response["tool_call"], dict):
            raise ProtocolError("expected one tool call")
        call = response["tool_call"]
        if (set(call) != {"id", "name", "arguments"} or
                type(call["id"]) is not str or not call["id"] or call["id"] in seen or
                call["name"] not in visible or not isinstance(call["arguments"], dict) or
                set(call["arguments"]) != {"key"} or type(call["arguments"]["key"]) is not str):
            raise ProtocolError("invalid or hidden call")
        if step + 1 == max_steps:
            raise BudgetExceeded("no remaining model step to consume result")
        seen.add(call["id"])
        messages.append({"role": "assistant", "tool_call": call})
        audit.append("tool_start")
        result = lookup(call["arguments"]["key"])
        audit.append("tool_end")
        messages.append({"role": "tool", "id": call["id"], "content": result})
    raise BudgetExceeded("model step limit")
