from abc import abstractmethod
from collections.abc import Sequence
from mini_langchain.core.messages import AIMessage, BaseMessage, normalize_input
from mini_langchain.core.runnable import Runnable, RunnableConfig, ensure_config

class BaseChatModel(Runnable[str | Sequence[BaseMessage], AIMessage]):
    def invoke(self, value: str | Sequence[BaseMessage], config: RunnableConfig | None = None) -> AIMessage:
        ensure_config(config)
        return self._generate(normalize_input(value))

    @abstractmethod
    def _generate(self, messages: list[BaseMessage]) -> AIMessage:
        raise NotImplementedError
