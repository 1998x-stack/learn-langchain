"""Channel merge policies; compute candidate state without committing writes."""
from dataclasses import dataclass
from copy import deepcopy
from collections.abc import Mapping, Callable
from .errors import InvalidUpdateError

@dataclass(frozen=True)
class LastValue:
    def apply(self, key, state, writes):
        if len(writes) != 1:
            raise InvalidUpdateError(f"multiple writes to LastValue field {key!r}")
        return deepcopy(writes[0])

@dataclass(frozen=True)
class BinaryOperatorAggregate:
    reducer: Callable

    def apply(self, key, state, writes):
        # Missing initial value: first write seeds the accumulator.
        # Supply explicit identity values for reducers that require them.
        values = iter(writes)
        value = deepcopy(state[key]) if key in state else deepcopy(next(values))
        for item in values:
            value = self.reducer(value, deepcopy(item))
        return deepcopy(value)

def apply_writes(channels, state, updates):
    """All-or-nothing state merge. Node external effects are not rolled back."""
    grouped = {}
    for update in updates:
        if not isinstance(update, Mapping):
            raise InvalidUpdateError("node must return a mapping or Command")
        for key, value in update.items():
            if key not in channels:
                raise InvalidUpdateError(f"unknown state field {key!r}")
            grouped.setdefault(key, []).append(value)
    candidate = deepcopy(state)
    for key, values in grouped.items():
        candidate[key] = channels[key].apply(key, state, values)
    return candidate
