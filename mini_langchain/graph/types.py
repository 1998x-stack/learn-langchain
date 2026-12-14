"""Teaching subset: local sends and commands; no cross-graph control."""
from dataclasses import dataclass
from typing import Any

START = "__start__"
END = "__end__"

@dataclass(frozen=True)
class Send:
    node: str
    arg: dict

@dataclass(frozen=True)
class Command:
    update: dict | None = None
    goto: str | Send | list[str | Send] | tuple[str | Send, ...] = ()
