"""Minimal injectable JSON HTTP transport. No SDK or framework dependency."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from typing import Protocol

class ProviderError(RuntimeError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status

class Transport(Protocol):
    def __call__(self, url: str, headers: dict, payload: dict, timeout: float) -> dict: ...

def post_json(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    request = Request(url, data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json", **headers
    }, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise ProviderError(f"provider HTTP {exc.code}", exc.code) from None
    except (URLError, TimeoutError, OSError):
        raise ProviderError("provider connection failed or timed out") from None
    except (ValueError, UnicodeError):
        raise ProviderError("provider returned invalid JSON") from None
    if not isinstance(result, dict):
        raise ProviderError("provider response must be an object")
    return result
