import json
import unittest
from mini_langchain.core.messages import AIMessage, HumanMessage, ToolCall, ToolMessage, to_wire, from_wire
from mini_langchain.core.tools import tool, ToolRegistry, ToolValidationError
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.models.deepseek import DeepSeekChatModel
from mini_langchain.models.anthropic import AnthropicChatModel
from mini_langchain.agents.loop import AgentExecutor, AgentLimitError, AgentProtocolError
from s08_tools.code import multiply

def call(id="c1", name="multiply", args=None):
    return ToolCall.create(id, name, {"a":6,"b":7} if args is None else args)

class ToolsTests(unittest.TestCase):
    def test_schema_and_validation(self):
        schema = multiply.to_schema()["function"]["parameters"]
        self.assertEqual(schema["required"], ["a"])
        self.assertEqual(schema["properties"]["b"], {"type":"integer","default":2})
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(multiply.invoke({"a":3}), 6)
        for args in ({}, {"a":True}, {"a":"2"}, {"a":1,"c":2}):
            with self.assertRaises(ToolValidationError):
                multiply.invoke(args)
        with self.assertRaises(ValueError):
            ToolRegistry([multiply,multiply])
        with self.assertRaises(TypeError):
            @tool
            def unsupported(a: list):
                """Unsupported type."""
                return a

    def test_error_results(self):
        @tool
        def fail(x: int):
            """Fails."""
            raise RuntimeError("secret")
        @tool
        def unserializable(x: int):
            """Return unsupported result."""
            return object()
        registry = ToolRegistry([multiply, fail, unserializable])
        cases = [(call(name="missing"), "unknown_tool"),
                 (ToolCall("c1","multiply","{"), "invalid_json_arguments"),
                 (ToolCall("c1","multiply",'{"a":1,"a":2}'), "invalid_json_arguments"),
                 (ToolCall("c1","multiply",'{"a":NaN}'), "invalid_json_arguments"),
                 (call(args={"a":False}), "invalid_tool_arguments"),
                 (call(name="fail",args={"x":1}), "tool_execution_failed"),
                 (call(name="unserializable",args={"x":1}), "nonserializable_tool_result")]
        for item, code in cases:
            result = registry.execute(item)
            self.assertEqual(result.status, "error")
            self.assertEqual(result.tool_call_id, item.id)
            self.assertEqual(json.loads(result.content), {"error":code})
        self.assertEqual(registry.execute(call(),max_result_chars=1).status,"error")

    def test_wire_roundtrip(self):
        c = ToolCall("id","multiply","{invalid")
        m = AIMessage("",tool_calls=(c,))
        self.assertEqual(from_wire(to_wire(m)), m)
        self.assertEqual(from_wire({"role":"assistant","content":None,"tool_calls":[c.to_wire()]}), m)
        self.assertEqual(to_wire(ToolMessage("oops","id","error")),
                         {"role":"tool","content":"oops","tool_call_id":"id"})

class AgentTests(unittest.TestCase):
    def test_fake_multiple_tools(self):
        fake = FakeChatModel([AIMessage("",tool_calls=(call(),call("c2",args={"a":3}))),
                              AIMessage("42 and 6",finish_reason="stop")])
        result = AgentExecutor(fake,[multiply]).invoke("calculate")
        self.assertEqual(result.answer,"42 and 6")
        self.assertEqual((result.model_calls,result.tool_calls),(2,2))
        self.assertEqual([m.content for m in fake.calls[1][-2:]], ["42","6"])

    def test_recovery_after_bad_args(self):
        fake = FakeChatModel([AIMessage("",tool_calls=(call(args={"a":"6"}),)),
            AIMessage("",tool_calls=(call("c2"),)),AIMessage("42")])
        result = AgentExecutor(fake,[multiply]).invoke("calculate")
        self.assertEqual(result.messages[2].status,"error")
        self.assertEqual(result.messages[4].content,"42")

    def test_preflight_prevents_actions(self):
        hits = []
        @tool
        def hit(x: int):
            """Record an invocation."""
            hits.append(x)
            return x
        c = ToolCall.create("id","hit",{"x":1})
        for calls, limits, error in [
            ((c,c),{},AgentProtocolError),
            ((c,ToolCall.create("id2","hit",{"x":2})),{"max_tool_calls":1},AgentLimitError),
            ((c,),{"max_steps":1},AgentLimitError)]:
            with self.assertRaises(error):
                AgentExecutor(FakeChatModel([AIMessage("",tool_calls=calls)]),[hit],**limits).invoke("q")
            self.assertEqual(hits,[])
        with self.assertRaises(AgentProtocolError):
            AgentExecutor(FakeChatModel([AIMessage("ok")]),[hit]).invoke([ToolMessage("r","id")])
        with self.assertRaises(AgentProtocolError):
            AgentExecutor(FakeChatModel([AIMessage("partial",finish_reason="length")]),[hit]).invoke("q")

    def test_history_repeated_id(self):
        history = [HumanMessage("q"),AIMessage("",tool_calls=(call(),)),ToolMessage("42","c1")]
        fake = FakeChatModel([AIMessage("",tool_calls=(call(),))])
        with self.assertRaises(AgentProtocolError):
            AgentExecutor(fake,[multiply]).invoke(history)

    def test_deepseek_two_turn_wire(self):
        seen = []
        c = call()
        def transport(url,headers,payload,timeout):
            seen.append(payload)
            if len(seen)==1:
                return {"choices":[{"message":{"role":"assistant","content":None,"tool_calls":[c.to_wire()]},"finish_reason":"tool_calls"}]}
            return {"choices":[{"message":{"role":"assistant","content":"42"},"finish_reason":"stop"}]}
        model = DeepSeekChatModel(api_key="fixture-key",transport=transport)
        result = AgentExecutor(model,[multiply]).invoke("calculate")
        self.assertEqual(result.answer,"42")
        self.assertEqual(seen[0]["thinking"],{"type":"disabled"})
        self.assertEqual(seen[0]["tools"],[multiply.to_schema()])
        self.assertEqual(seen[1]["messages"][1]["tool_calls"],[c.to_wire()])
        self.assertEqual(seen[1]["messages"][2],{"role":"tool","content":"42","tool_call_id":"c1"})
        model.invoke("plain")
        self.assertNotIn("tools",seen[2])
        self.assertNotIn("thinking",seen[2])
        with self.assertRaises(NotImplementedError):
            AnthropicChatModel(api_key="fixture",model="fixture").bind_tools([multiply])
