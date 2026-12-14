"""Minimal injectable JSON HTTP transport. No SDK or framework dependency."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from typing import Protocol

class ProviderError(RuntimeError):
    """Sanitized provider failure.

    ``transient`` marks failures that may succeed on an immediate retry
    (connection reset, DNS hiccup, socket timeout). Authentication, request
    and response-shape failures are never transient.
    """

    def __init__(self, message: str, status: int | None = None, transient: bool = False):
        super().__init__(message)
        self.status = status
        self.transient = transient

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
        raise ProviderError(f"provider HTTP {exc.code}", exc.code,
                            exc.code in (408, 425, 429, 500, 502, 503, 504)) from None
    except (URLError, TimeoutError, OSError):
        raise ProviderError("provider connection failed or timed out", None, True) from None
    except (ValueError, UnicodeError):
        raise ProviderError("provider returned invalid JSON") from None
    if not isinstance(result, dict):
        raise ProviderError("provider response must be an object")
    return result
