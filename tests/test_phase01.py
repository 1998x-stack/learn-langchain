import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from mini_langchain.core.messages import (
    AIMessage, HumanMessage, SystemMessage, ToolMessage, Usage, from_wire, to_wire
)
from mini_langchain.models.openai import OpenAIChatModel, raw_completion
from mini_langchain.models.deepseek import DeepSeekChatModel
from mini_langchain.models.anthropic import AnthropicChatModel
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.models.transport import post_json, ProviderError

class PhaseOneTests(unittest.TestCase):
    def test_wire_roundtrip(self):
        for m in (SystemMessage("s"), HumanMessage("q"), AIMessage("a"), ToolMessage("r", "id1")):
            self.assertEqual(from_wire(to_wire(m)), m)

    def test_metadata_not_sent(self):
        m = AIMessage("a", Usage(2, 3), "stop")
        self.assertEqual(to_wire(m), {"role": "assistant", "content": "a"})
        self.assertEqual(m.usage.total_tokens, 5)

    def test_bad_messages(self):
        with self.assertRaises(ValueError):
            from_wire({"role": "other", "content": "a"})
        with self.assertRaises(TypeError):
            HumanMessage(3)
        with self.assertRaises(ValueError):
            ToolMessage("result", "")
        with self.assertRaises(ValueError):
            Usage(-1, 2)

    def test_fake_script_and_input(self):
        fake = FakeChatModel(["hello"])
        self.assertEqual(fake.invoke("hi").content, "hello")
        self.assertEqual(fake.calls[0], (HumanMessage("hi"),))
        with self.assertRaises(RuntimeError):
            fake.invoke("next")
        with self.assertRaises(ValueError):
            fake.invoke([])

    def test_openai_compatible_wire(self):
        seen = []
        def transport(url, headers, payload, timeout):
            seen.append((url, headers, payload, timeout))
            return {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 2, "completion_tokens": 3}}
        model = DeepSeekChatModel(api_key="test-only", transport=transport)
        reply = model.invoke([SystemMessage("s"), HumanMessage("q")])
        self.assertEqual(reply, AIMessage("ok", Usage(2, 3), "stop"))
        url, headers, payload, timeout = seen[0]
        self.assertEqual(url, "https://api.deepseek.com/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer test-only")
        self.assertEqual(payload, {"model": "deepseek-flash", "messages": [
            {"role": "system", "content": "s"}, {"role": "user", "content": "q"}], "stream": False})
        self.assertEqual(timeout, 60)

    def test_anthropic_wire(self):
        seen = []
        def transport(url, headers, payload, timeout):
            seen.append((url, headers, payload))
            return {"content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}],
                    "stop_reason": "end_turn", "usage": {"input_tokens": 5, "output_tokens": 2}}
        model = AnthropicChatModel(api_key="test-only", model="fixture", transport=transport)
        self.assertEqual(model.invoke([SystemMessage("s"), HumanMessage("q")]),
                         AIMessage("ab", Usage(5, 2), "end_turn"))
        url, headers, payload = seen[0]
        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(headers["x-api-key"], "test-only")
        self.assertEqual(payload["system"], "s")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "q"}])
        with self.assertRaises(ValueError):
            model.invoke([HumanMessage("q"), SystemMessage("late")])

    def test_malformed_and_unsupported(self):
        model = OpenAIChatModel(api_key="test-only", model="fixture", transport=lambda *a: {"choices": []})
        with self.assertRaises(ProviderError):
            model.invoke("q")
        with self.assertRaises(ValueError):
            model.invoke([ToolMessage("r", "id")])
        with self.assertRaises(ValueError):
            raw_completion(api_key="your_api_key_here", base_url="https://example.org",
                           model="fixture", messages=[])

    def test_http_error_sanitized(self):
        with patch("mini_langchain.models.transport.urlopen", side_effect=HTTPError(
                "https://example.org", 429, "secret payload", {}, None)):
            with self.assertRaises(ProviderError) as caught:
                post_json("https://example.org", {}, {}, 1)
            self.assertEqual(caught.exception.status, 429)
            self.assertNotIn("secret payload", str(caught.exception))

    def test_connection_error(self):
        with patch("mini_langchain.models.transport.urlopen", side_effect=URLError("secret")):
            with self.assertRaisesRegex(ProviderError, "connection failed"):
                post_json("https://example.org", {}, {}, 1)

if __name__ == "__main__":
    unittest.main()
