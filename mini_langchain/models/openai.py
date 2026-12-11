"""OpenAI-compatible Chat Completions adapter (text-only in Phase 1)."""
from mini_langchain.core.messages import AIMessage, ToolMessage, Usage, to_wire
from .base import BaseChatModel
from .transport import ProviderError, Transport, post_json

def raw_completion(*, api_key: str, base_url: str, model: str,
                   messages: list[dict], timeout: float = 60,
                   transport: Transport = post_json) -> dict:
    if not api_key or api_key == "your_api_key_here" or not model:
        raise ValueError("configure a real API key and model for live calls")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    return transport(base_url.rstrip("/") + "/chat/completions",
                     {"Authorization": f"Bearer {api_key}"},
                     {"model": model, "messages": messages, "stream": False}, timeout)

class OpenAIChatModel(BaseChatModel):
    def __init__(self, *, api_key: str, model: str,
                 base_url: str = "https://api.openai.com/v1",
                 timeout: float = 60, transport: Transport = post_json):
        self.api_key, self.model, self.base_url = api_key, model, base_url
        self.timeout, self.transport = timeout, transport

    def _generate(self, messages):
        if any(isinstance(m, ToolMessage) for m in messages):
            raise ValueError("tool conversations are introduced in Phase 3")
        result = raw_completion(api_key=self.api_key, base_url=self.base_url,
                                model=self.model, messages=[to_wire(m) for m in messages],
                                timeout=self.timeout, transport=self.transport)
        try:
            choice = result["choices"][0]
            message = choice["message"]
            if message.get("tool_calls") or not isinstance(message["content"], str):
                raise ValueError("unsupported response")
            usage = result.get("usage")
            tokens = Usage(usage["prompt_tokens"], usage["completion_tokens"]) if usage else None
            return AIMessage(message["content"], tokens, choice.get("finish_reason"))
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise ProviderError("invalid or unsupported completion response") from None
