import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from mini_langchain.agents import create_agent
from mini_langchain.agents.harness import ApprovalError
from mini_langchain.agents.middleware import AgentMiddleware,SkillRouter,ModelRouter
from mini_langchain.agents.structured import JsonStrategy,ToolStrategy,StructuredOutputError
from mini_langchain.core.messages import AIMessage,ToolCall,ToolMessage
from mini_langchain.core.tools import tool
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.persistence import SQLiteSaver,SQLiteStore,CheckpointConflict
from s21_middleware.code import Trace
from s22_interrupt.code import experiment
from s08_tools.code import multiply

def response(name="multiply",id="c",args=None):
    return AIMessage("",tool_calls=(ToolCall.create(id,name,{"a":3} if args is None else args),))

class HarnessTests(unittest.TestCase):
    def test_factory_and_middleware_order(self):
        events=[]
        model=FakeChatModel([response(),AIMessage("6")])
        result=create_agent(model,[multiply],middleware=[Trace("a",events),Trace("b",events)]).invoke("q")
        self.assertEqual((result.answer,result.model_calls,result.tool_calls),("6",2,1))
        self.assertEqual(events[:10],["a:before_agent","b:before_agent","a:before_model","b:before_model",
            "a:model_enter","b:model_enter","b:model_exit","a:model_exit","b:after_model","a:after_model"])
        self.assertEqual(events[10:14],["a:tool_enter","b:tool_enter","b:tool_exit","a:tool_exit"])
        self.assertEqual(events[-2:],["b:after_agent","a:after_agent"])

    def test_hidden_tool_cannot_execute(self):
        hits=[]
        @tool
        def hidden(x:int):
            """Track hidden invocation."""
            hits.append(x)
            return x
        model=FakeChatModel([response("hidden",args={"x":1}),AIMessage("denied")])
        r=create_agent(model,[hidden],middleware=[SkillRouter({"other":[]})]).invoke("q")
        self.assertEqual(hits,[])
        self.assertEqual(r.messages[-2].status,"error")
        self.assertIn("tool_not_visible",r.messages[-2].content)

    def test_model_route(self):
        default=FakeChatModel([])
        other=FakeChatModel(["selected"])
        r=create_agent(default,middleware=[ModelRouter({"x":other})]).invoke("q",attributes={"model_route":"x"})
        self.assertEqual(r.answer,"selected")
        self.assertEqual(default.calls,[])

    def test_wrapper_cannot_call_twice_or_substitute(self):
        class Twice(AgentMiddleware):
            def wrap_model_call(self,r,h):
                h(r)
                return h(r)
        with self.assertRaises(RuntimeError):
            create_agent(FakeChatModel(["a","b"]),middleware=[Twice()]).invoke("q")
        class Substitute(AgentMiddleware):
            def wrap_tool_call(self,r,h):
                from dataclasses import replace
                return h(replace(r,call=ToolCall.create("c","multiply",{"a":99})))
        with self.assertRaises(ApprovalError):
            create_agent(FakeChatModel([response()]),[multiply],middleware=[Substitute()]).invoke("q")

    def test_structured(self):
        r=create_agent(FakeChatModel(['{"total":6}']),response_format=JsonStrategy({"total":int})).invoke("q")
        self.assertEqual(r.structured_response,{"total":6})
        for bad in ('{"total":true}','{"total":6,"extra":1}','{"total":6,"total":7}','not JSON'):
            with self.assertRaises(StructuredOutputError):
                create_agent(FakeChatModel([bad]),response_format=JsonStrategy({"total":int})).invoke("q")
        r=create_agent(FakeChatModel([response("submit_structured_response",args={"total":6})]),
                        response_format=ToolStrategy({"total":int})).invoke("q")
        self.assertEqual(r.structured_response,{"total":6})
        self.assertIsInstance(r.messages[-1],ToolMessage)
        self.assertEqual(r.tool_calls,0)

    def test_durable_review_decisions(self):
        with TemporaryDirectory() as root:
            hits=[]
            @tool
            def action(x:int):
                """Record action."""
                hits.append(x)
                return x
            saver=SQLiteSaver(Path(root)/"cp.sqlite")
            def build(model):
                return create_agent(model,[action],checkpointer=saver,approval_tools=["action"])
            agent=build(FakeChatModel([response("action",args={"x":4})]))
            paused=agent.invoke("q",thread_id="t",user_id="u")
            self.assertEqual(paused.status,"interrupted")
            self.assertEqual(hits,[])
            with self.assertRaises(ApprovalError):
                agent.resume("t",user_id="other")
            with self.assertRaises(CheckpointConflict):
                agent.resume("t",user_id="u",expected_version=paused.version-1,run_id=paused.run_id,decisions={"c":"approve"})
            with self.assertRaises(ApprovalError):
                agent.resume("t",user_id="u",expected_version=paused.version,run_id=paused.run_id,decisions={})
            with self.assertRaises(ApprovalError):
                agent.resume("t",user_id="u",config={"_approval_decisions":{"c":"approve"}})
            self.assertEqual(hits,[])
            agent=build(FakeChatModel(["done"]))
            self.assertEqual(agent.resume("t",user_id="u").status,"interrupted")
            done=agent.resume("t",user_id="u",expected_version=paused.version,run_id=paused.run_id,decisions={"c":"approve"})
            self.assertEqual(done.answer,"done")
            self.assertEqual(hits,[4])
            with self.assertRaises(CheckpointConflict):
                agent.resume("t",user_id="u",expected_version=paused.version,run_id=paused.run_id,decisions={"c":"approve"})
            self.assertEqual(hits,[4])

    def test_approval_both_outcomes(self):
        for decision,expected in (("approve",7),("reject",0)):
            with TemporaryDirectory() as root:
                r=experiment(root,decision)
                self.assertEqual(r["effect_before_approval"],0)
                self.assertEqual(r["effect_after_resume"],expected)
                self.assertEqual(r["receipts"],int(decision=="approve"))
                self.assertEqual(r["structured_response"],{"total":expected})
                self.assertEqual(r["final_status"],"completed")

    def test_memory_and_history(self):
        class Read(AgentMiddleware):
            def before_model(self,r):
                self.items=r.runtime.search_memory("style")
                return r
        with TemporaryDirectory() as root:
            store=SQLiteStore(Path(root)/"mem.sqlite")
            store.put(("u","prefs"),"style",{"style":"brief"})
            store.put(("v","prefs"),"style",{"style":"private"})
            hook=Read()
            model=FakeChatModel(["a","b"])
            agent=create_agent(model,middleware=[hook],store=store,
                checkpointer=SQLiteSaver(Path(root)/"cp.sqlite"))
            agent.invoke("one",thread_id="t",user_id="u")
            r=agent.invoke("two",thread_id="t",user_id="u")
            self.assertEqual([m.content for m in r.messages],["one","a","two","b"])
            self.assertEqual([i.value for i in hook.items],[{"style":"brief"}])
