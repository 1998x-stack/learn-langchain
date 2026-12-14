"""Explicit opt-in live provider selection. No key is ever a default."""
import os
from .deepseek import DeepSeekChatModel
from .openai import OpenAIChatModel
from .anthropic import AnthropicChatModel

# provider -> (adapter, default base URL, default model, extra constructor options).
# The iagent entry was verified against the live gateway on 2026-12-14 by
# scripts/discover_provider_capabilities.py: OpenAI-compatible chat completions,
# function calling, json_object and strict json_schema response formats are
# supported, so native schema support is enabled only for that provider.
PROVIDERS = {
    "deepseek": (DeepSeekChatModel, "https://api.deepseek.com", "deepseek-flash", {}),
    "openai": (OpenAIChatModel, "https://api.openai.com/v1", "", {}),
    "anthropic": (AnthropicChatModel, "https://api.anthropic.com", "", {}),
    "iagent": (OpenAIChatModel, "https://iagent.iauto.com/v1", "iagent/standard",
               {"native_json_schema": True}),
}

# Pi Agent stores this gateway credential as IAUTO_API_KEY. Reusing it avoids a
# duplicate secret on disk; the value is still only read from the environment.
FALLBACK_KEY_ENV = {"iagent": "IAUTO_API_KEY"}

def provider_settings(provider=None):
    """Resolve provider name, adapter class, model and base URL without a key."""
    provider = (provider or os.getenv("LLM_PROVIDER", "deepseek")).lower()
    if provider not in PROVIDERS:
        raise ValueError("unsupported provider")
    cls, url, default_model, _ = PROVIDERS[provider]
    prefix = provider.upper()
    return {
        "provider": provider,
        "adapter": cls,
        "model": os.getenv(prefix + "_MODEL", default_model),
        "base_url": os.getenv(prefix + "_BASE_URL", url),
        "api_key_env": [prefix + "_API_KEY", FALLBACK_KEY_ENV.get(provider)],
    }

def live_model(provider=None):
    settings = provider_settings(provider)
    api_key = ""
    for name in settings["api_key_env"]:
        if name and os.getenv(name):
            api_key = os.environ[name]
            break
    return settings["adapter"](api_key=api_key,
                               model=settings["model"],
                               base_url=settings["base_url"],
                               timeout=float(os.getenv("REQUEST_TIMEOUT", "60")),
                               **PROVIDERS[settings["provider"]][3])
