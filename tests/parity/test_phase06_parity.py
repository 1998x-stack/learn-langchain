import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import TypedDict
from mini_langchain.graph import StateGraph,START,END
from mini_langchain.persistence.sqlite import DurableGraph,SQLiteSaver
from mini_langchain.persistence.store import SQLiteStore
from mini_langchain.persistence.short_memory import trim_history
from mini_langchain.core.messages import HumanMessage,AIMessage
try:
    from langgraph.store.memory import InMemoryStore
    from langchain_core.messages import HumanMessage as H,AIMessage as A,trim_messages
    from s17_checkpoint.official import build as official_graph
except ModuleNotFoundError as exc:
    if exc.name not in ("langgraph","langchain_core"):
        raise
    InMemoryStore=None

@unittest.skipIf(InMemoryStore is None,"install parity extra")
class MemoryParity(unittest.TestCase):
    def test_checkpoint_state_and_thread(self):
        class State(TypedDict):
            n:int
        g=StateGraph(State).add_node("inc",lambda s:{"n":s["n"]+1}).add_edge(START,"inc").add_edge("inc",END).compile()
        with TemporaryDirectory() as root:
            r=DurableGraph(g,SQLiteSaver(Path(root)/"cp.sqlite"),graph_revision="v1")
            official=official_graph()
            for tid,n in [("a",2),("b",10)]:
                r.start(tid,{"n":n})
                config={"configurable":{"thread_id":tid}}
                self.assertEqual(r.resume(tid).frame.state,official.invoke({"n":n},config))
            self.assertEqual(r.saver.get("a").frame.state,official.get_state({"configurable":{"thread_id":"a"}}).values)

    def test_trim_complete_suffix(self):
        ours=trim_history([HumanMessage("a"),AIMessage("b"),HumanMessage("c"),AIMessage("d")],2,counter=len)
        official=trim_messages([H(content="a"),A(content="b"),H(content="c"),A(content="d")],
                               max_tokens=2,token_counter=len,strategy="last",start_on="human")
        self.assertEqual([m.content for m in ours.messages],[m.content for m in official])

    def test_store_namespace(self):
        with TemporaryDirectory() as root:
            a=SQLiteStore(Path(root)/"store.sqlite")
            b=InMemoryStore()
            for ns,key,value in [(("u","p"),"x",{"text":"alpha"}),(("other","p"),"x",{"text":"beta"})]:
                a.put(ns,key,value)
                b.put(ns,key,value)
            self.assertEqual(a.get(("u","p"),"x").value,b.get(("u","p"),"x").value)
            self.assertEqual([i.key for i in a.search(("u",))],[i.key for i in b.search(("u",))])
