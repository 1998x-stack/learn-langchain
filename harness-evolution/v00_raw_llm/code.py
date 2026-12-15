"""One request, no agent loop."""
from typing import Callable


def run(model: Callable, question: str) -> str:
    response = model([{"role": "user", "content": question}], ())
    if set(response) != {"content"} or not isinstance(response["content"], str):
        raise ValueError("expected text response")
    return response["content"]
