"""V06: scoped continuations, authorization and response provenance.
Trusted synchronous extensions; not a sandbox or durable transaction protocol.
"""
from copy import deepcopy
from dataclasses import dataclass
from typing import Callable
from threading import current_thread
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


class ContinuationError(ProtocolError):
    pass


class AuthorizationError(ProtocolError):
    pass


class Scope:
    """Own one logical call. Each layer's handler also expires when that layer exits."""
    def __init__(self, *, single_use: bool):
        self.single_use = single_use
        self.owner = current_thread()
        self.active = True
        self.violation = False

    def reject(self, reason: str):
        if self.active:
            self.violation = True
        raise ContinuationError(reason)

    def check(self):
        if not self.active:
            self.reject("continuation expired")
        if current_thread() is not self.owner:
            self.reject("continuation used outside owner thread")

    def wrap(self, wrappers, terminal):
        handler = terminal
        for wrapper in reversed(tuple(wrappers)):
            if not callable(wrapper):
                raise TypeError("wrapper must be callable")
            inner = handler

            def layer(wrapper=wrapper, inner=inner):
                active, used, busy = True, False, False

                def next_call():
                    nonlocal used, busy
                    self.check()
                    if not active:
                        self.reject("wrapper already exited")
                    if busy or (self.single_use and used):
                        self.reject("continuation reentry or reuse")
                    used = busy = True
                    try:
                        return inner()
                    finally:
                        busy = False

                try:
                    return wrapper(next_call)
                finally:
                    active = False

            handler = layer
        try:
            result = handler()
            if self.violation:
                raise ContinuationError("continuation violation during call")
            return result
        finally:
            self.active = False


def build_request(messages: list[dict], role: str, select_tools=None) -> tuple[list[dict], tuple[str, ...]]:
    allowed = ("lookup",) if role == "reader" else ()
    selected = allowed if select_tools is None else select_tools(allowed)
    if (type(selected) is not tuple or any(type(n) is not str for n in selected)
            or len(set(selected)) != len(selected) or not set(selected) <= set(allowed)):
        raise AuthorizationError("selector must return an authorized subset")
    return ([{"role": "system", "content": "Use only exposed tools."}] + deepcopy(messages), selected)


def retry_once(on_retry=lambda: None):
    def wrap(next_call):
        try:
            return next_call()
        except TransientFailure:
            on_retry()
            return next_call()
    return wrap


@dataclass(frozen=True, slots=True)
class ToolCall:
    id: str
    name: str
    key: str

    def wire(self) -> dict:
        return {"id": self.id, "name": self.name, "arguments": {"key": self.key}}


@dataclass(frozen=True, slots=True)
class ToolReceipt:
    call_id: str
    result: int


def parse_call(response: dict) -> ToolCall:
    if set(response) != {"tool_call"} or type(response["tool_call"]) is not dict:
        raise ProtocolError("expected one tool call")
    call = response["tool_call"]
    if (set(call) != {"id", "name", "arguments"} or type(call["id"]) is not str
            or not call["id"] or type(call["name"]) is not str
            or type(call["arguments"]) is not dict or set(call["arguments"]) != {"key"}
            or type(call["arguments"]["key"]) is not str):
        raise ProtocolError("invalid call envelope")
    return ToolCall(call["id"], call["name"], call["arguments"]["key"])


def validate_response(response):
    if type(response) is not dict:
        raise ProtocolError("expected response dict")
    if set(response) == {"content"} and type(response["content"]) is str:
        return
    parse_call(response)


class ModelBoundary:
    def __init__(self, model: Callable, events: Events, max_attempts: int, wrappers=None):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("positive attempt limit required")
        self.model, self.events = model, events
        self.max_attempts, self.attempts = max_attempts, 0
        self.wrappers = (retry_once(lambda: events.emit("retry")),) if wrappers is None else tuple(wrappers)

    def attempt(self, request, visible):
        if self.attempts >= self.max_attempts:
            raise BudgetExceeded("physical model attempt limit")
        self.attempts += 1
        self.events.emit("physical_model_start", self.attempts)
        try:
            response = self.model(deepcopy(request), visible)
            validate_response(response)
        except Exception:
            self.events.emit("physical_model_error", self.attempts)
            raise
        self.events.emit("physical_model_end", self.attempts)
        return deepcopy(response)

    def invoke(self, request, visible, evidence):
        self.events.emit("logical_model_start")
        # Per-logical-call identity and value witnesses. Old/copy/edited results
        # cannot be relabelled as current model results by wrapper return metadata.
        observed = []
        scope = Scope(single_use=False)

        def terminal():
            scope.check()
            response = self.attempt(request, visible)
            observed.append((response, deepcopy(response), self.attempts))
            return response

        try:
            response = scope.wrap(self.wrappers, terminal)
            validate_response(response)
            attempt = next((n for obj, snapshot, n in observed
                            if response is obj and response == snapshot), None)
            origin = "model" if attempt is not None else "synthetic"
            kind = "text" if "content" in response else "tool_call"
            evidence.append({"kind": kind, "origin": origin, "attempt": attempt})
            if kind == "tool_call" and origin != "model":
                raise AuthorizationError("synthetic or modified tool call")
        except Exception:
            self.events.emit("logical_model_error")
            raise
        self.events.emit("logical_model_end")
        return deepcopy(response)


class ToolBoundary:
    def __init__(self, lookup: Callable, events: Events, wrappers=()):
        self.lookup, self.events = lookup, events
        self.wrappers = tuple(wrappers)

    def validate(self, response, visible, seen):
        call = parse_call(response)
        if call.name != "lookup" or call.name not in visible:
            raise AuthorizationError("tool not authorized")
        if call.id in seen:
            raise ProtocolError("duplicate call id")
        return call

    def execute(self, call: ToolCall) -> int:
        scope = Scope(single_use=True)
        used = False
        receipt = None
        expected = None

        def terminal():
            nonlocal used, receipt, expected
            scope.check()
            if used:
                scope.reject("tool terminal already used")
            used = True  # consume before effect, even on exception
            self.events.emit("tool_start")
            try:
                result = self.lookup(call.key)
                if type(result) is not int:
                    raise ProtocolError("invalid tool result")
            except Exception:
                self.events.emit("tool_error")
                raise
            self.events.emit("tool_end")
            receipt = ToolReceipt(call.id, result)
            expected = (call.id, result)
            return receipt

        try:
            result = scope.wrap(self.wrappers, terminal)
            if (receipt is None or result is not receipt
                    or (result.call_id, result.result) != expected):
                raise ProtocolError("tool wrapper must return actual receipt")
        except Exception:
            self.events.emit("tool_control_error")
            raise
        return result.result


def _run(model, lookup, question, events, *, role, max_steps, max_attempts,
         wrappers, tool_wrappers, select_tools, evidence):
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("positive step limit required")
    boundary = ModelBoundary(model, events, max_attempts, wrappers)
    tools = ToolBoundary(lookup, events, tool_wrappers)
    messages = [{"role": "user", "content": question}]
    seen: set[str] = set()
    for step in range(max_steps):
        request, visible = build_request(messages, role, select_tools)
        response = boundary.invoke(request, visible, evidence)
        if "content" in response:
            return response["content"]
        call = tools.validate(response, visible, seen)
        if step + 1 == max_steps:
            raise BudgetExceeded("no remaining model step to consume result")
        seen.add(call.id)
        messages.append({"role": "assistant", "tool_call": call.wire()})
        result = tools.execute(call)
        messages.append({"role": "tool", "id": call.id, "content": result})
    raise BudgetExceeded("model step limit")


def run(model: Callable, lookup: Callable, question: str, audit: list[str], *,
        role: str = "reader", max_steps: int = 3, max_attempts: int = 4,
        hooks=(), wrappers=None, tool_wrappers=(), select_tools=None,
        evidence: list[dict] | None = None) -> str:
    events = Events(audit, hooks)
    events.emit("run_start")
    try:
        answer = _run(model, lookup, question, events, role=role, max_steps=max_steps,
                      max_attempts=max_attempts, wrappers=wrappers, tool_wrappers=tool_wrappers,
                      select_tools=select_tools, evidence=[] if evidence is None else evidence)
    except Exception:
        events.emit("run_error")
        raise
    events.emit("run_end")
    return answer
