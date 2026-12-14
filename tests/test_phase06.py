import operator
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict,Annotated
from concurrent.futures import ThreadPoolExecutor
from mini_langchain.graph import StateGraph,START,END
from mini_langchain.graph.pregel import RunFrame,Task
from mini_langchain.core.messages import HumanMessage,SystemMessage,AIMessage,ToolCall,ToolMessage,Usage
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.persistence.codec import dumps_frame,loads_frame
from mini_langchain.persistence.sqlite import SQLiteSaver,DurableGraph,CheckpointConflict
from mini_langchain.persistence.effects import IdempotentCounter
from mini_langchain.persistence.short_memory import trim_history,ThreadChat,ContextBudgetError,extractive_summary
from mini_langchain.persistence.store import SQLiteStore
from s17_checkpoint.code import experiment

class State(TypedDict):
    n:int
    items:Annotated[list[int],operator.add]

def graph():
    return StateGraph(State).add_node("a",lambda s:{"n":s["n"]+1}).add_node("b",lambda s:{"n":s["n"]+1}).add_edge(START,"a").add_edge("a","b").add_edge("b",END).compile()

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)

    def runtime(self,revision="v1"):
        return DurableGraph(graph(),SQLiteSaver(self.path/"cp.sqlite"),graph_revision=revision)

    def test_codec_full_message_roundtrip(self):
        frame=RunFrame({"messages":[SystemMessage("s",id="s1"),HumanMessage("q"),
              AIMessage("",Usage(2,3),"tool_calls",(ToolCall("c","x","{bad"),),id="a1"),
              ToolMessage("error","c","error",id="t1")],
              "tag":{"t":"assistant","v":"not a type"},"tuple":(1,2)},
              (Task("b",{"n":2}),),(frozenset({"a"}),),3)
        self.assertEqual(loads_frame(dumps_frame(frame)),frame)
        for value in (object(),float("nan"),{1:"bad"}):
            with self.assertRaises(TypeError):
                dumps_frame(RunFrame({"x":value},(),()))

    def test_restart_history_and_isolation(self):
        r=self.runtime()
        a=r.start("a",{"n":1})
        b=r.start("b",{"n":100})
        next_a,_=r.advance("a",a.version)
        self.assertEqual(next_a.frame.state["n"],2)
        reopened=self.runtime()
        final=reopened.resume("a")
        self.assertEqual(final.frame.state["n"],3)
        self.assertEqual(reopened.saver.get("b").frame.state["n"],100)
        self.assertEqual([c.version for c in reopened.saver.history("a")],[0,1,2])
        self.assertEqual(reopened.saver.get("a",0).frame.state["n"],1)
        self.assertEqual(reopened.resume("a"),final)
        second=reopened.start("a",{"n":9},expected_version=final.version)
        self.assertNotEqual(second.run_id,final.run_id)
        self.assertEqual(second.version,3)
        self.assertEqual(reopened.resume("a").frame.state["n"],11)

    def test_stale_and_revision(self):
        r=self.runtime()
        a=r.start("a",{"n":0})
        with self.assertRaises(CheckpointConflict):
            r.start("a",{"n":10},expected_version=a.version)
        r.advance("a",a.version)
        with self.assertRaises(CheckpointConflict):
            r.advance("a",a.version)
        with self.assertRaises(CheckpointConflict):
            self.runtime("changed").resume("a")

    def test_concurrent_advance_only_one_execution(self):
        hits=[]
        lock=threading.Lock()
        def node(s):
            with lock: hits.append(s["n"])
            return {"n":s["n"]+1}
        g=StateGraph(State).add_node("a",node).add_edge(START,"a").add_edge("a",END).compile()
        r=DurableGraph(g,SQLiteSaver(self.path/"cp.sqlite"),graph_revision="v")
        a=r.start("a",{"n":0})
        def attempt(_):
            try:
                r.advance("a",a.version)
                return "ok"
            except CheckpointConflict:
                return "stale"
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt,range(2))),["ok","stale"])
        self.assertEqual(hits,[0])

    def test_failed_step_and_encoding_rollback(self):
        for action in (lambda s:{"n":object()},lambda s:{"unknown":1}):
            g=StateGraph(State).add_node("a",action).add_edge(START,"a").add_edge("a",END).compile()
            r=DurableGraph(g,SQLiteSaver(self.path/"cp.sqlite"),graph_revision="v")
            tid=str(id(action))
            a=r.start(tid,{"n":0})
            with self.assertRaises(Exception):
                r.advance(tid,a.version)
            self.assertEqual(r.saver.get(tid),a)

    def test_real_process_crash_and_effect_dedup(self):
        result=experiment(self.path)
        self.assertEqual(result,{"initial_version":0,"crash_exit":71,
            "checkpoint_version_after_crash":0,"pending_after_crash":["apply"],
            "effect_after_crash":7,"final_version":1,"final_total":7,
            "effect_after_resume":7,"receipt_count":1})
        counter=IdempotentCounter(self.path/"effects.sqlite")
        with self.assertRaises(CheckpointConflict):
            counter.apply("demo-op-1",8)

    def test_turn_trim_preserves_tool_pairs(self):
        messages=[SystemMessage("s"),HumanMessage("old"),AIMessage("old answer"),
            HumanMessage("new"),AIMessage("",tool_calls=(ToolCall.create("c","x",{}),)),
            ToolMessage("result","c"),AIMessage("final")]
        window=trim_history(messages,5,counter=len)
        self.assertEqual(window.messages,tuple([messages[0]]+messages[3:]))
        self.assertEqual(len(window.dropped),2)
        self.assertLessEqual(len(extractive_summary(window.dropped,max_chars=8)),8)
        with self.assertRaises(ContextBudgetError):
            trim_history(messages,4,counter=len)
        self.assertEqual(len(messages),7)

    def test_thread_chat_reopen_and_trim(self):
        saver=SQLiteSaver(self.path/"chat.sqlite")
        model=FakeChatModel(["a1","b1"])
        chat=ThreadChat(model,saver,budget=3,counter=len)
        chat.invoke("a","a question")
        chat.invoke("b","b secret")
        second=FakeChatModel(["a2"])
        chat=ThreadChat(second,SQLiteSaver(self.path/"chat.sqlite"),budget=3,counter=len)
        chat.invoke("a","a second")
        self.assertEqual([m.content for m in second.calls[0]],["a question","a1","a second"])
        self.assertEqual(len(saver.get("a").frame.state["messages"]),4)
        self.assertEqual(len(saver.get("b").frame.state["messages"]),2)
        chat.begin_turn("a","pending")
        with self.assertRaises(CheckpointConflict):
            chat.begin_turn("a","overwrite")

    def test_store_version_prefix_delete_reopen(self):
        db=self.path/"memory.sqlite"
        store=SQLiteStore(db)
        a=store.put(("a","prefs"),"style",{"text":"concise technical"})
        store.put(("ab","prefs"),"style",{"text":"technical"})
        store.put(("a","facts"),"note",{"text":"graph runtime"})
        self.assertEqual([i.key for i in store.search(("a",),query="technical")],["style"])
        b=store.put(a.namespace,a.key,{"text":"updated"},expected_version=a.version)
        self.assertEqual(b.version,2)
        with self.assertRaises(CheckpointConflict):
            store.put(a.namespace,a.key,{},expected_version=a.version)
        reopened=SQLiteStore(db)
        self.assertEqual(reopened.get(a.namespace,a.key),b)
        self.assertTrue(reopened.delete(a.namespace,a.key,expected_version=b.version))
        self.assertIsNone(reopened.get(a.namespace,a.key))
        c=reopened.put(a.namespace,a.key,{"text":"recreated"})
        self.assertEqual(c.version,4)
        with self.assertRaises(CheckpointConflict):
            reopened.delete(a.namespace,a.key,expected_version=b.version)
        self.assertEqual([i.key for i in reopened.search(("a",))],["note","style"])
