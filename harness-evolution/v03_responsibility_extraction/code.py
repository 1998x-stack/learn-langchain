"""Extract responsibilities only after the physical-attempt requirement.

No hook or plugin interface yet. The loop owns transcript and logical steps;
the model boundary owns physical attempts; the tool boundary owns dispatch.
"""
from copy import deepcopy
from typing import Callable
from fixture import BudgetExceeded, ProtocolError, TransientFailure


def build_request(messages: list[dict], role: str) -> tuple[list[dict], tuple[str, ...]]:
    return ([{"role": "system", "content": "Use only exposed tools."}] + deepcopy(messages),
            ("lookup",) if role == "reader" else ())


class ModelBoundary:
    def __init__(self, model: Callable, audit: list[str], max_attempts: int):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("positive attempt limit required")
        self.model, self.audit = model, audit
        self.max_attempts, self.attempts = max_attempts, 0

    def invoke(self, request: list[dict], visible: tuple[str, ...]) -> dict:
        self.audit.append("logical_model_start")
        for retry in range(2):
            if self.attempts >= self.max_attempts:
                raise BudgetExceeded("physical model attempt limit")
            self.attempts += 1
            self.audit.append("physical_model_start")
            try:
                response = self.model(deepcopy(request), visible)
            except TransientFailure:
                self.audit.append("physical_model_error")
                if retry == 1:
                    raise
                self.audit.append("retry")
            except Exception:
                self.audit.append("physical_model_error")
                raise
            else:
                self.audit.append("physical_model_end")
                self.audit.append("logical_model_end")
                return response
        raise AssertionError("unreachable")


class ToolBoundary:
    def __init__(self, lookup: Callable, audit: list[str]):
        self.lookup, self.audit = lookup, audit

    def validate(self, response: dict, visible: tuple[str, ...], seen: set[str]) -> dict:
        if set(response) != {"tool_call"} or not isinstance(response["tool_call"], dict):
            raise ProtocolError("expected one tool call")
        call = response["tool_call"]
        if (set(call) != {"id", "name", "arguments"} or
                type(call["id"]) is not str or not call["id"] or call["id"] in seen or
                call["name"] not in visible or not isinstance(call["arguments"], dict) or
                set(call["arguments"]) != {"key"} or type(call["arguments"]["key"]) is not str):
            raise ProtocolError("invalid or hidden call")
        return call

    def execute(self, call: dict) -> int:
        # Internal method: the orchestrator validates first; not a public security boundary.
        self.audit.append("tool_start")
        result = self.lookup(call["arguments"]["key"])
        self.audit.append("tool_end")
        return result


def run(model: Callable, lookup: Callable, question: str, audit: list[str], *,
        role: str = "reader", max_steps: int = 3, max_attempts: int = 4) -> str:
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("positive step limit required")
    boundary = ModelBoundary(model, audit, max_attempts)
    tools = ToolBoundary(lookup, audit)
    messages = [{"role": "user", "content": question}]
    seen: set[str] = set()
    for step in range(max_steps):
        request, visible = build_request(messages, role)
        response = boundary.invoke(request, visible)
        if set(response) == {"content"} and isinstance(response["content"], str):
            return response["content"]
        call = tools.validate(response, visible, seen)
        if step + 1 == max_steps:
            raise BudgetExceeded("no remaining model step to consume result")
        seen.add(call["id"])
        messages.append({"role": "assistant", "tool_call": call})
        result = tools.execute(call)
        messages.append({"role": "tool", "id": call["id"], "content": result})
    raise BudgetExceeded("model step limit")
