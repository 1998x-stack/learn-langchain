from abc import abstractmethod
from copy import deepcopy
from collections.abc import Sequence
from mini_langchain.core.messages import AIMessage, BaseMessage, normalize_input
from mini_langchain.core.runnable import Runnable, RunnableConfig, ensure_config

class BaseChatModel(Runnable[str | Sequence[BaseMessage], AIMessage]):
    def invoke(self, value: str | Sequence[BaseMessage], config: RunnableConfig | None = None) -> AIMessage:
        ensure_config(config)
        return self._generate(normalize_input(value))

    def bind_tools(self, tools):
        raise NotImplementedError("this model does not support tool binding")

    @abstractmethod
    def _generate(self, messages: list[BaseMessage]) -> AIMessage:
        raise NotImplementedError

class BoundChatModel(Runnable):
    """Request-local binding; never mutate the underlying model."""
    def __init__(self, model, schemas):
        self.model = model
        self._schemas = deepcopy(schemas)

    def invoke(self, input, config=None):
        ensure_config(config)
        return self.model._generate_with_tools(normalize_input(input), deepcopy(self._schemas))
