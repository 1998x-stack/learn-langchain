import os
from .deepseek import DeepSeekChatModel
from .openai import OpenAIChatModel
from .anthropic import AnthropicChatModel

def live_model():
    provider = os.getenv("LLM_PROVIDER", "deepseek").lower()
    providers = {
        "deepseek": (DeepSeekChatModel, "https://api.deepseek.com", "deepseek-flash"),
        "openai": (OpenAIChatModel, "https://api.openai.com/v1", ""),
        "anthropic": (AnthropicChatModel, "https://api.anthropic.com", ""),
    }
    if provider not in providers:
        raise ValueError("unsupported provider")
    cls, url, default_model = providers[provider]
    prefix = provider.upper()
    return cls(api_key=os.getenv(prefix + "_API_KEY", ""),
               model=os.getenv(prefix + "_MODEL", default_model),
               base_url=os.getenv(prefix + "_BASE_URL", url),
               timeout=float(os.getenv("REQUEST_TIMEOUT", "60")))
