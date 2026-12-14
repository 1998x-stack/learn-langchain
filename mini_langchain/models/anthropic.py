"""Anthropic adapter: system prompt is separate from conversation messages."""
from mini_langchain.core.messages import AIMessage, SystemMessage, ToolMessage, to_wire, parse_usage
from .base import BaseChatModel
from .transport import ProviderError, Transport, post_json

class AnthropicChatModel(BaseChatModel):
    def __init__(self, *, api_key: str, model: str,
                 base_url: str = "https://api.anthropic.com", timeout: float = 60,
                 max_tokens: int = 1024, transport: Transport = post_json):
        self.api_key, self.model, self.base_url = api_key, model, base_url
        self.timeout, self.max_tokens, self.transport = timeout, max_tokens, transport

    def _generate(self, messages):
        if not self.api_key or self.api_key == "your_api_key_here" or not self.model:
            raise ValueError("configure API key and model")
        if self.timeout <= 0 or self.max_tokens <= 0:
            raise ValueError("positive timeout and max_tokens required")
        systems, conversation = [], []
        for m in messages:
            if isinstance(m, SystemMessage):
                if conversation:
                    raise ValueError("only leading system messages supported")
                systems.append(m.content)
            elif isinstance(m, ToolMessage) or (isinstance(m, AIMessage) and m.tool_calls):
                raise ValueError("Anthropic tool protocol is not implemented")
            else:
                conversation.append(to_wire(m))
        if not conversation:
            raise ValueError("conversation required")
        payload = {"model": self.model, "max_tokens": self.max_tokens, "messages": conversation}
        if systems:
            payload["system"] = "\n\n".join(systems)
        result = self.transport(self.base_url.rstrip("/") + "/v1/messages",
                                {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                                payload, self.timeout)
        try:
            blocks = result["content"]
            if any(b["type"] != "text" for b in blocks):
                raise ValueError("non-text block unsupported")
            text = "".join(b["text"] for b in blocks)
            tokens = parse_usage(result.get("usage"),
                                 input_key="input_tokens", output_key="output_tokens")
            return AIMessage(text, tokens, result.get("stop_reason"))
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ProviderError("invalid or unsupported Anthropic response") from None
