import unittest
try:
    from langgraph.types import Command
    from s22_interrupt.official import build
except ModuleNotFoundError as exc:
    if exc.name!="langgraph": raise
    Command=None

@unittest.skipIf(Command is None,"install parity extra")
class HarnessParity(unittest.TestCase):
    def test_official_interrupt_resume(self):
        graph=build()
        config={"configurable":{"thread_id":"demo"}}
        first=graph.invoke({},config)
        self.assertIn("__interrupt__",first)
        self.assertTrue(graph.invoke(Command(resume=True),config)["approved"])

    def test_actual_create_agent_tool_loop(self):
        from s20_agent_factory.official import run
        from s08_tools.code import multiply
        from mini_langchain.agents import create_agent
        from mini_langchain.models.fake import FakeChatModel
        from mini_langchain.core.messages import AIMessage,ToolCall
        mini=create_agent(FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("c","multiply",{"a":3}),)),
                                         AIMessage("6")]),[multiply]).invoke("q")
        official=run()
        self.assertEqual([m.content for m in mini.messages],[m.content for m in official["messages"]])
        self.assertEqual(official["messages"][-2].tool_call_id,mini.messages[-2].tool_call_id)
