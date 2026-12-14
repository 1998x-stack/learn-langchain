import unittest
from mini_langchain.graph import add_messages
from mini_langchain.core.messages import HumanMessage
from s13_state_graph.code import build as linear
from s14_reducers.code import build as reducers
from s15_routing.code import build as routing
from s16_pregel.code import build as pregel
try:
    from langgraph.graph import add_messages as official_add
    from langchain_core.messages import HumanMessage as OfficialHuman
    from s13_state_graph.official import build as official_linear
    from s14_reducers.official import build as official_reducers
    from s15_routing.official import build as official_routing
    from s16_pregel.official import build as official_pregel
except ModuleNotFoundError as exc:
    if exc.name != "langgraph":
        raise
    official_add=None

@unittest.skipIf(official_add is None,"install parity extra")
class GraphParity(unittest.TestCase):
    def test_linear(self):
        self.assertEqual(linear().invoke({"x":5}),official_linear().invoke({"x":5}))
    def test_reducers(self):
        a=reducers().invoke({"items":[]})
        b=official_reducers().invoke({"items":[]})
        self.assertEqual(sorted(a["items"]),sorted(b["items"]))
    def test_message_identity(self):
        a=add_messages([HumanMessage("a",id="1")],[HumanMessage("b",id="1")])
        b=official_add([OfficialHuman(content="a",id="1")],[OfficialHuman(content="b",id="1")])
        self.assertEqual([(m.id,m.content) for m in a],[(m.id,m.content) for m in b])
    def test_routing(self):
        self.assertEqual(routing().invoke({"n":0}),official_routing().invoke({"n":0}))
    def test_send(self):
        data={"numbers":[2,3,4],"squares":[]}
        a=pregel().invoke(data)
        b=official_pregel().invoke(data)
        self.assertEqual(a["total"],b["total"])
        self.assertEqual(sorted(a["squares"]),sorted(b["squares"]))
