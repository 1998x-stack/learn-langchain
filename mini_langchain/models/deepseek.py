"""DeepSeek uses the OpenAI-compatible Chat Completions wire format."""
from .openai import OpenAIChatModel

class DeepSeekChatModel(OpenAIChatModel):
    def __init__(self, *, api_key: str, model: str = "deepseek-flash",
                 base_url: str = "https://api.deepseek.com", **kwargs):
        super().__init__(api_key=api_key, model=model, base_url=base_url, **kwargs)
