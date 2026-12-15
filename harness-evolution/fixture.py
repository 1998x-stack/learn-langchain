"""Test apparatus only: a scripted model and a real local read function.

The wire format is deliberately reduced, not an OpenAI-compatible API.
No network, token usage, wall-clock or provider performance claims.
"""
from copy import deepcopy


class TransientFailure(Exception):
    pass


class ProtocolError(ValueError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class Fixture:
    def __init__(self, scenario: str):
        if scenario not in ("direct", "normal", "transient", "hidden", "duplicate", "malformed"):
            raise ValueError("unknown scenario")
        self.scenario = scenario
        self.requests: list[dict] = []
        self.effects: list[str] = []
        self.successes = 0

    def model(self, messages: list[dict], tools: tuple[str, ...]) -> dict:
        self.requests.append({"messages": deepcopy(messages), "tools": list(tools)})
        if self.scenario == "transient" and len(self.requests) in (1, 3):
            raise TransientFailure("scripted temporary failure")
        self.successes += 1
        if self.scenario == "direct":
            return {"content": "direct answer"}
        if self.successes == 1 or self.scenario == "duplicate":
            return {"tool_call": {"id": "c1", "name": "lookup",
                                  "arguments": {"key": 7 if self.scenario == "malformed" else "alpha"}}}
        # A final response is scripted, but depends on a correlated real tool result.
        if messages[-1] != {"role": "tool", "id": "c1", "content": 7}:
            raise ProtocolError("missing correlated result")
        return {"content": "7"}

    def lookup(self, key: str) -> int:
        if type(key) is not str or key != "alpha":
            raise ProtocolError("unknown lookup key")
        self.effects.append(key)
        return 7
