from collections import deque
from collections.abc import Iterable
from mini_langchain.core.messages import AIMessage
from .base import BaseChatModel

class FakeChatModel(BaseChatModel):
    """Scripted responses; never represents real model inference."""
    def __init__(self, responses: Iterable[str | AIMessage]):
        self.responses = deque(responses)
        self.calls = []

    def _generate(self, messages):
        self.calls.append(tuple(messages))
        if not self.responses:
            raise RuntimeError("fake response script exhausted")
        result = self.responses.popleft()
        return result if isinstance(result, AIMessage) else AIMessage(result)
