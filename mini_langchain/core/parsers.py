import json
from .messages import AIMessage
from .runnable import Runnable

class StrOutputParser(Runnable):
    def invoke(self, input, config=None):
        if isinstance(input, AIMessage):
            return input.content
        if isinstance(input, str):
            return input
        raise TypeError("expected AIMessage or text")

    def transform(self, chunks, config=None):
        for chunk in chunks:
            yield self.invoke(chunk, config)

    async def atransform(self, chunks, config=None):
        async for chunk in chunks:
            yield self.invoke(chunk, config)

class JsonOutputParser(Runnable):
    """Strict complete JSON; no Markdown fences or partial JSON repair."""
    def invoke(self, input, config=None):
        return json.loads(StrOutputParser().invoke(input, config))
