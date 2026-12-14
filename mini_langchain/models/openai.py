"""OpenAI-compatible text and function-call adapter."""
from mini_langchain.core.messages import AIMessage, ToolMessage, to_wire, from_wire, parse_usage
from mini_langchain.core.tools import ToolRegistry
from mini_langchain.core.runnable import RunnableLambda
from mini_langchain.core.messages import normalize_input
from copy import deepcopy
from .base import BaseChatModel, BoundChatModel
from .transport import ProviderError, Transport, post_json

def raw_completion(*, api_key: str, base_url: str, model: str,
                   messages: list[dict], timeout: float = 60,
                   transport: Transport = post_json, tools=None, extra_body=None) -> dict:
    if not api_key or api_key == "your_api_key_here" or not model:
        raise ValueError("configure a real API key and model for live calls")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    payload = {"model": model, "messages": messages, "stream": False}
    if tools:
        payload["tools"] = tools
    if extra_body:
        if set(extra_body) & set(payload):
            raise ValueError("extra_body cannot override base fields")
        payload.update(extra_body)
    return transport(base_url.rstrip("/") + "/chat/completions",
                     {"Authorization": f"Bearer {api_key}"}, payload, timeout)

class OpenAIChatModel(BaseChatModel):
    def __init__(self, *, api_key: str, model: str,
                 base_url: str = "https://api.openai.com/v1",
                 timeout: float = 60, transport: Transport = post_json,
                 native_json_schema: bool = False):
        self.api_key, self.model, self.base_url = api_key, model, base_url
        self.timeout, self.transport = timeout, transport
        self.native_json_schema = native_json_schema is True

    def bind_tools(self, tools):
        return BoundChatModel(self, ToolRegistry(tools).schemas())

    def bind_response_format(self, tools, schema):
        if not self.native_json_schema:
            raise ValueError("native JSON schema support must be explicitly enabled for this model")
        schemas = ToolRegistry(tools).schemas()
        response_format = {"type":"json_schema","json_schema":{
            "name":"structured_response","strict":True,"schema":deepcopy(schema)}}
        return RunnableLambda(lambda value: self._request(normalize_input(value),schemas,
                                                          response_format=response_format))

    def _tool_options(self):
        return {}

    def _generate(self, messages):
        if any(isinstance(m, ToolMessage) or (isinstance(m, AIMessage) and m.tool_calls) for m in messages):
            raise ValueError("tool conversations require a bound model")
        return self._request(messages, None)

    def _generate_with_tools(self, messages, schemas):
        return self._request(messages, schemas)

    def _request(self, messages, schemas, *, response_format=None):
        options = self._tool_options() if schemas is not None else {}
        if response_format is not None:
            options = {**options, "response_format": response_format}
        result = raw_completion(api_key=self.api_key, base_url=self.base_url,
                                model=self.model, messages=[to_wire(m) for m in messages],
                                timeout=self.timeout, transport=self.transport, tools=schemas,
                                extra_body=options or None)
        try:
            choice = result["choices"][0]
            message = choice["message"]
            reply = from_wire({"role": "assistant", **message})
            if not isinstance(reply, AIMessage) or (reply.tool_calls and not schemas):
                raise ValueError("unexpected response type or tool calls")
            tokens = parse_usage(result.get("usage"),
                                 input_key="prompt_tokens", output_key="completion_tokens")
            return AIMessage(reply.content, tokens, choice.get("finish_reason"), reply.tool_calls)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise ProviderError("invalid or unsupported completion response") from None
