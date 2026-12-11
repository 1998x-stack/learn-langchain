"""Text and chat prompt templates; Python str.format, not a sandbox."""
from .runnable import Runnable
from .messages import SystemMessage, HumanMessage, AIMessage
from collections.abc import Mapping

class PromptTemplate(Runnable):
    def __init__(self, template: str):
        self.template = template

    @classmethod
    def from_template(cls, template):
        return cls(template)

    def invoke(self, input, config=None):
        if not isinstance(input, Mapping):
            raise TypeError("prompt input must be a mapping")
        return self.template.format_map(input)

class ChatPromptTemplate(Runnable):
    def __init__(self, templates):
        self.templates = tuple(templates)
        if not self.templates or any(role not in ("system", "human", "user", "ai", "assistant")
                                     for role, _ in self.templates):
            raise ValueError("unsupported or empty chat template")

    @classmethod
    def from_messages(cls, templates):
        return cls(templates)

    def invoke(self, input, config=None):
        if not isinstance(input, Mapping):
            raise TypeError("prompt input must be a mapping")
        classes = {"system": SystemMessage, "human": HumanMessage, "user": HumanMessage,
                   "ai": AIMessage, "assistant": AIMessage}
        return [classes[role](template.format_map(input)) for role, template in self.templates]
