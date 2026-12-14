"""Reducers must be pure. Explicit message identity is not tool_call_id."""
from copy import deepcopy
from mini_langchain.core.messages import BaseMessage

def add_messages(left, right):
    """Append ID-less/new messages; replace explicit matching IDs in place.

    No UUID assignment, RemoveMessage or tuple/dict coercion in this subset.
    """
    result = list(deepcopy(left))
    positions = {}
    for i, message in enumerate(result):
        if not isinstance(message, BaseMessage):
            raise TypeError("expected message objects")
        if message.id is not None:
            if message.id in positions:
                raise ValueError("duplicate message id in existing state")
            positions[message.id] = i
    if isinstance(right, BaseMessage):
        right = [right]
    for message in right:
        if not isinstance(message, BaseMessage):
            raise TypeError("expected message objects")
        message = deepcopy(message)
        if message.id is not None and message.id in positions:
            result[positions[message.id]] = message
        else:
            if message.id is not None:
                positions[message.id] = len(result)
            result.append(message)
    return result
