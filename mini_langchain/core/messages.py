"""Small text-only message protocol; tool calls arrive in Phase 3."""
from dataclasses import dataclass, field
from typing import Literal, Mapping, Sequence

Role = Literal["system", "user", "assistant", "tool"]

@dataclass(frozen=True)
class BaseMessage:
    content: str
    role: Role = field(init=False)

    def __post_init__(self):
        if not isinstance(self.content, str):
            raise TypeError("content must be text")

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

@dataclass(frozen=True)
class AIMessage(BaseMessage):
    role: Role = field(default="assistant", init=False)
    usage: Usage | None = None
    finish_reason: str | None = None

@dataclass(frozen=True)
class ToolMessage(BaseMessage):
    tool_call_id: str
    role: Role = field(default="tool", init=False)

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.tool_call_id, str) or not self.tool_call_id:
            raise ValueError("tool_call_id required")

def to_wire(message: BaseMessage) -> dict:
    data = {"role": message.role, "content": message.content}
    if isinstance(message, ToolMessage):
        data["tool_call_id"] = message.tool_call_id
    return data

def from_wire(data: Mapping) -> BaseMessage:
    role, content = data["role"], data["content"]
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
