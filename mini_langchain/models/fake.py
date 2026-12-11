from collections import deque
from collections.abc import Iterable
from threading import Lock
from mini_langchain.core.messages import AIMessage
from .base import BaseChatModel

class FakeChatModel(BaseChatModel):
    """Scripted responses; concurrent calls consume in lock acquisition order."""
    def __init__(self, responses: Iterable[str | AIMessage]):
        self.responses = deque(responses)
        self.calls = []
        self._lock = Lock()

    def _generate(self, messages):
        with self._lock:
            self.calls.append(tuple(messages))
            if not self.responses:
                raise RuntimeError("fake response script exhausted")
            result = self.responses.popleft()
        return result if isinstance(result, AIMessage) else AIMessage(result)
