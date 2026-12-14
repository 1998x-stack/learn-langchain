"""Text messages and lossless OpenAI-compatible function call envelopes."""
import json
from dataclasses import dataclass, field
from typing import Literal, Mapping, Sequence

Role = Literal["system", "user", "assistant", "tool"]

@dataclass(frozen=True)
class BaseMessage:
    content: str
    role: Role = field(init=False)
    id: str | None = field(default=None, kw_only=True)

    def __post_init__(self):
        if not isinstance(self.content, str):
            raise TypeError("content must be text")
        if self.id is not None and (not isinstance(self.id, str) or not self.id):
            raise ValueError("message id must be nonempty text")

@dataclass(frozen=True)
class SystemMessage(BaseMessage):
    role: Role = field(default="system", init=False)

@dataclass(frozen=True)
class HumanMessage(BaseMessage):
    role: Role = field(default="user", init=False)

@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int

    def __post_init__(self):
        if any(type(n) is not int or n < 0 for n in (self.input_tokens, self.output_tokens)):
            raise ValueError("token counts must be nonnegative integers")

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

def parse_usage(raw, *, input_key: str, output_key: str) -> Usage | None:
    """Reported token counts, or None when the provider block is unusable.

    A provider that reports a partial or null usage block must not make an
    otherwise valid completion fail, and a missing count must never be
    reported as zero. Unknown stays None.
    """
    if not isinstance(raw, Mapping):
        return None
    try:
        return Usage(raw[input_key], raw[output_key])
    except (KeyError, TypeError, ValueError):
        return None

@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str

    def __post_init__(self):
        if any(not isinstance(v, str) or not v for v in (self.id, self.name)):
            raise ValueError("tool call id and name required")
        if not isinstance(self.arguments, str):
            raise TypeError("arguments must be raw JSON text")

    @classmethod
    def create(cls, id: str, name: str, args: dict):
        return cls(id, name, json.dumps(args, ensure_ascii=False, allow_nan=False))

    @property
    def args(self):
        def reject_constant(value):
            raise ValueError("nonfinite JSON number")
        def unique_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate JSON key")
                result[key] = value
            return result
        value = json.loads(self.arguments, parse_constant=reject_constant,
                           object_pairs_hook=unique_object)
        if not isinstance(value, dict):
            raise ValueError("tool arguments must be a JSON object")
        return value

    def to_wire(self):
        return {"id": self.id, "type": "function",
                "function": {"name": self.name, "arguments": self.arguments}}

    @classmethod
    def from_wire(cls, data):
        if data["type"] != "function":
            raise ValueError("unsupported tool type")
        return cls(data["id"], data["function"]["name"], data["function"]["arguments"])

@dataclass(frozen=True)
class AIMessage(BaseMessage):
    role: Role = field(default="assistant", init=False)
    usage: Usage | None = None
    finish_reason: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()

    def __post_init__(self):
        super().__post_init__()
        calls = tuple(self.tool_calls)
        if any(not isinstance(c, ToolCall) for c in calls):
            raise TypeError("expected ToolCall objects")
        object.__setattr__(self, "tool_calls", calls)

@dataclass(frozen=True)
class ToolMessage(BaseMessage):
    tool_call_id: str
    status: Literal["success", "error"] = "success"
    role: Role = field(default="tool", init=False)

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.tool_call_id, str) or not self.tool_call_id:
            raise ValueError("tool_call_id required")
        if self.status not in ("success", "error"):
            raise ValueError("invalid tool status")

def to_wire(message: BaseMessage) -> dict:
    data = {"role": message.role, "content": message.content}
    if isinstance(message, AIMessage) and message.tool_calls:
        data["tool_calls"] = [call.to_wire() for call in message.tool_calls]
    if isinstance(message, ToolMessage):
        data["tool_call_id"] = message.tool_call_id
    return data

def from_wire(data: Mapping) -> BaseMessage:
    role, content = data["role"], data["content"]
    if role == "assistant":
        calls = tuple(ToolCall.from_wire(c) for c in (data.get("tool_calls") or []))
        return AIMessage("" if content is None and calls else content, tool_calls=calls)
    if role == "tool":
        return ToolMessage(content, data["tool_call_id"])
    classes = {"system": SystemMessage, "user": HumanMessage, "assistant": AIMessage}
    if role not in classes:
        raise ValueError("unknown message role")
    return classes[role](content)

def normalize_input(value: str | Sequence[BaseMessage]) -> list[BaseMessage]:
    if isinstance(value, str):
        return [HumanMessage(value)]
    messages = list(value)
    if not messages or any(not isinstance(m, (SystemMessage, HumanMessage, AIMessage, ToolMessage)) for m in messages):
        raise ValueError("expected nonempty supported message sequence")
    return messages
