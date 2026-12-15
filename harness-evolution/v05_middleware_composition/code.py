"""Observation hooks plus model-call control wrappers. Tool execution is not wrapped."""
from copy import deepcopy
from dataclasses import dataclass
from typing import Callable
from fixture import BudgetExceeded, ProtocolError, TransientFailure


@dataclass(frozen=True, slots=True)
class Event:
    name: str
    attempt: int | None = None


class Events:
    def __init__(self, audit: list[str], hooks=()):
        self.audit = audit
        self.hooks = tuple(hooks)
        if not all(callable(hook) for hook in self.hooks):
            raise TypeError("hooks must be callable")

    def emit(self, name: str, attempt: int | None = None) -> None:
        self.audit.append(name)
        event = Event(name, attempt)
        for hook in self.hooks:
            try:
                hook(event)  # Return values are deliberately ignored.
            except Exception:
                # Observation failures must not replace execution failures.
                self.audit.append("observer_error")


def build_request(messages: list[dict], role: str) -> tuple[list[dict], tuple[str, ...]]:
    return ([{"role": "system", "content": "Use only exposed tools."}] + deepcopy(messages),
            ("lookup",) if role == "reader" else ())


Handler = Callable[[], dict]
Wrapper = Callable[[Handler], dict]


def compose(wrappers: tuple[Wrapper, ...], terminal: Handler) -> Handler:
    """First registered is outermost. A model continuation may be called repeatedly."""
    handler = terminal
    for wrapper in reversed(wrappers):
        if not callable(wrapper):
            raise TypeError("wrapper must be callable")
        inner = handler
        def layer(wrapper=wrapper, inner=inner):
            return wrapper(inner)
        handler = layer
    return handler


def retry_once(on_retry: Callable[[], None] = lambda: None) -> Wrapper:
    def wrap(next_call: Handler) -> dict:
        try:
            return next_call()
        except TransientFailure:
            on_retry()
            return next_call()
    return wrap


class ModelBoundary:
    def __init__(self, model: Callable, events: Events, max_attempts: int, wrappers=None):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("positive attempt limit required")
        self.model, self.events = model, events
        self.max_attempts, self.attempts = max_attempts, 0
        self.wrappers = (retry_once(lambda: events.emit("retry")),) if wrappers is None else tuple(wrappers)

    def attempt(self, request: list[dict], visible: tuple[str, ...]) -> dict:
        if self.attempts >= self.max_attempts:
            raise BudgetExceeded("physical model attempt limit")
        self.attempts += 1
        self.events.emit("physical_model_start", self.attempts)
        try:
            response = self.model(deepcopy(request), visible)
        except Exception:
            self.events.emit("physical_model_error", self.attempts)
            raise
        self.events.emit("physical_model_end", self.attempts)
        return response

    def invoke(self, request: list[dict], visible: tuple[str, ...]) -> dict:
        self.events.emit("logical_model_start")
        try:
            handler = compose(self.wrappers, lambda: self.attempt(request, visible))
            response = handler()
            if not isinstance(response, dict):
                raise ProtocolError("model wrapper must return a response mapping")
        except Exception:
            self.events.emit("logical_model_error")
            raise
        self.events.emit("logical_model_end")
        return response


class ToolBoundary:
    def __init__(self, lookup: Callable, events: Events):
        self.lookup, self.events = lookup, events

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
        self.events.emit("tool_start")
        try:
            result = self.lookup(call["arguments"]["key"])
        except Exception:
            self.events.emit("tool_error")
            raise
        self.events.emit("tool_end")
        return result


def _run(model: Callable, lookup: Callable, question: str, events: Events, *,
        role: str = "reader", max_steps: int = 3, max_attempts: int = 4, wrappers=None) -> str:
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("positive step limit required")
    boundary = ModelBoundary(model, events, max_attempts, wrappers)
    tools = ToolBoundary(lookup, events)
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


def run(model: Callable, lookup: Callable, question: str, audit: list[str], *,
        role: str = "reader", max_steps: int = 3, max_attempts: int = 4,
        hooks=(), wrappers=None) -> str:
    events = Events(audit, hooks)
    events.emit("run_start")
    try:
        answer = _run(model, lookup, question, events, role=role,
                      max_steps=max_steps, max_attempts=max_attempts, wrappers=wrappers)
    except Exception:
        events.emit("run_error")
        raise
    events.emit("run_end")
    return answer
