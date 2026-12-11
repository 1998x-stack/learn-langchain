from abc import ABC, abstractmethod
from collections.abc import Sequence
from mini_langchain.core.messages import AIMessage, BaseMessage, normalize_input

class BaseChatModel(ABC):
    def invoke(self, value: str | Sequence[BaseMessage], config: dict | None = None) -> AIMessage:
        # Config is reserved for Phase 2; accepting it preserves the future signature.
        return self._generate(normalize_input(value))

    @abstractmethod
    def _generate(self, messages: list[BaseMessage]) -> AIMessage:
        raise NotImplementedError
