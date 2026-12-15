"""A bounded single-tool agent, deliberately specialized to lookup."""
from typing import Callable
from fixture import BudgetExceeded, ProtocolError


def run(model: Callable, lookup: Callable, question: str, *, max_steps: int = 3) -> str:
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("positive step limit required")
    messages = [{"role": "user", "content": question}]
    seen: set[str] = set()
    for step in range(max_steps):
        response = model(messages, ("lookup",))
        if set(response) == {"content"} and isinstance(response["content"], str):
            return response["content"]
        if set(response) != {"tool_call"} or not isinstance(response["tool_call"], dict):
            raise ProtocolError("expected one tool call")
        call = response["tool_call"]
        if (set(call) != {"id", "name", "arguments"} or
                type(call["id"]) is not str or not call["id"] or call["id"] in seen or
                call["name"] != "lookup" or not isinstance(call["arguments"], dict) or
                set(call["arguments"]) != {"key"} or type(call["arguments"]["key"]) is not str):
            raise ProtocolError("invalid call")
        if step + 1 == max_steps:
            raise BudgetExceeded("no remaining model step to consume result")
        seen.add(call["id"])
        messages.append({"role": "assistant", "tool_call": call})
        result = lookup(call["arguments"]["key"])
        messages.append({"role": "tool", "id": call["id"], "content": result})
    raise BudgetExceeded("model step limit")
