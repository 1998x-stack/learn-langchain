import unittest
from s08_tools.code import multiply
from mini_langchain.core.messages import ToolCall
from mini_langchain.core.tools import ToolRegistry
try:
    from langchain_core.tools import tool
    from langchain_core.utils.function_calling import convert_to_openai_tool
except ModuleNotFoundError as exc:
    if exc.name != "langchain_core":
        raise
    tool = None

@unittest.skipIf(tool is None,"install optional parity extra")
class PhaseThreeParity(unittest.TestCase):
    def test_tool_schema_and_result(self):
        @tool
        def product(a: int, b: int = 2) -> int:
            """Multiply two integers."""
            return a*b
        official = convert_to_openai_tool(product)["function"]["parameters"]
        mini = multiply.to_schema()["function"]["parameters"]
        self.assertEqual(official["required"],mini["required"])
        self.assertEqual({k:v["type"] for k,v in official["properties"].items()},
                         {k:v["type"] for k,v in mini["properties"].items()})
        result = product.invoke({"type":"tool_call","name":"product","args":{"a":6,"b":7},"id":"call_1"})
        ours = ToolRegistry([multiply]).execute(ToolCall.create("call_1","multiply",{"a":6,"b":7}))
        self.assertEqual((result.content,result.tool_call_id),(ours.content,ours.tool_call_id))
