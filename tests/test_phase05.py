import operator
import threading
import unittest
from typing import TypedDict, Annotated
from mini_langchain.graph import StateGraph, START, END, Command, Send, add_messages
from mini_langchain.graph.errors import (GraphCompileError, InvalidUpdateError, GraphRecursionError,
                                         GraphTaskLimitError, GraphDeadlockError)
from mini_langchain.core.messages import HumanMessage, AIMessage, ToolCall, to_wire
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.agents.loop import AgentExecutor, AgentLimitError
from mini_langchain.agents.graph_agent import GraphAgent
from s08_tools.code import multiply
from s13_state_graph.code import build as linear
from s14_reducers.code import build as parallel
from s15_routing.code import build as loop
from s16_pregel.code import build as fanout

class State(TypedDict):
    n: int
    items: Annotated[list[int],operator.add]
    total: int

class GraphTests(unittest.TestCase):
    def test_linear_and_compiled_snapshot(self):
        self.assertEqual(linear().invoke({"x":5}),{"x":6,"answer":12})
        g=StateGraph(State).add_node("a",lambda s:{"n":1}).add_edge(START,"a").add_edge("a",END)
        compiled=g.compile()
        g.add_node("b",lambda s:{"n":2}).add_edge("a","b").add_edge("b",END)
        self.assertEqual(compiled.invoke({}),{"n":1})
        self.assertEqual(g.compile().invoke({}),{"n":2})

    def test_compile_validation(self):
        for g in (StateGraph(State),StateGraph(State).add_node("a",lambda s:{}).add_edge(START,"missing"),
                  StateGraph(State).add_node("a",lambda s:{}).add_edge(START,"a"),
                  StateGraph(State).add_node("a",lambda s:{}).add_node("b",lambda s:{})
                    .add_edge(START,"a").add_edge("a",END).add_edge("b",END)):
            with self.assertRaises(GraphCompileError):
                g.compile()

    def test_reducers_message_ids(self):
        self.assertEqual(parallel().invoke({"items":[]})["items"],["left","right"])
        m=add_messages([HumanMessage("a",id="1"),HumanMessage("b")],
                       [HumanMessage("new",id="1"),HumanMessage("c")])
        self.assertEqual([x.content for x in m],["new","b","c"])
        self.assertEqual(to_wire(m[0]),{"role":"user","content":"new"})

    def test_conflict_atomicity(self):
        g=StateGraph(State)
        g.add_node("a",lambda s:{"n":1,"items":[1]})
        g.add_node("b",lambda s:{"n":2,"items":[2]})
        g.add_edge(START,"a").add_edge(START,"b").add_edge("a",END).add_edge("b",END)
        graph=g.compile()
        frame=graph.start({"n":0,"items":[]})
        with self.assertRaises(InvalidUpdateError):
            graph.advance(frame)
        self.assertEqual(frame.state,{"n":0,"items":[]})
        self.assertEqual(frame.step,0)
        self.assertEqual(len(frame.pending),2)

    def test_snapshot_parallel_barrier(self):
        barrier=threading.Barrier(2,timeout=3)
        def node(s):
            s["items"].append(99) # private input copy
            barrier.wait()
            return {"items":[len(s["items"])]}
        g=StateGraph(State).add_node("a",node).add_node("b",node)
        g.add_node("join",lambda s:{"total":sum(s["items"])})
        g.add_edge(START,"a").add_edge(START,"b").add_edge(["a","b"],"join").add_edge("join",END)
        data={"items":[]}
        events=list(g.compile().stream_steps(data,{"max_concurrency":2}))
        self.assertEqual(data,{"items":[]})
        self.assertEqual(events[0].state,{"items":[1,1]})
        self.assertEqual(events[0].next_nodes,("join",))
        self.assertEqual(events[1].state,{"items":[1,1],"total":2})

    def test_join_uneven_paths(self):
        g=StateGraph(State)
        for name,v in [("a",1),("b",2),("c",3)]:
            g.add_node(name,lambda s,v=v:{"items":[v]})
        g.add_node("join",lambda s:{"total":sum(s["items"])})
        g.add_edge(START,"a").add_edge(START,"b").add_edge("b","c")
        g.add_edge(["a","c"],"join").add_edge("join",END)
        events=list(g.compile().stream_steps({"items":[]}))
        self.assertEqual([e.tasks for e in events],[("a","b"),("c",),("join",)])
        self.assertEqual(events[-1].state["total"],6)

    def test_router_sees_own_update_only(self):
        g=StateGraph(State)
        g.add_node("a",lambda s:{"n":1}).add_node("b",lambda s:{"total":8})
        g.add_node("next",lambda s:{"items":[s["n"],s["total"]]})
        g.add_edge(START,"a").add_edge(START,"b").add_edge("b",END)
        g.add_conditional_edges("a",lambda s:"go" if s["n"]==1 and s["total"]==0 else "stop",
                                {"go":"next","stop":END})
        g.add_edge("next",END)
        self.assertEqual(g.compile().invoke({"n":0,"total":0,"items":[]})["items"],[1,8])

    def test_command_and_send_limits(self):
        self.assertEqual(loop().invoke({"n":0}),{"n":3})
        with self.assertRaises(GraphRecursionError):
            loop().invoke({"n":0},{"recursion_limit":2})
        events=list(fanout().stream_steps({"numbers":[2,3,4],"squares":[]}))
        self.assertEqual([e.tasks for e in events],[("dispatch",),("square","square","square"),("sum",)])
        self.assertEqual(events[-1].state["total"],29)
        self.assertEqual(fanout().invoke({"numbers":[],"squares":[]})["total"],0)
        with self.assertRaises(GraphTaskLimitError):
            fanout().invoke({"numbers":[2,3,4],"squares":[]},{"max_graph_tasks":2})

    def test_invalid_updates_and_routes(self):
        for action in (lambda s:None,lambda s:{"unknown":1},lambda s:Command(goto="a")):
            g=StateGraph(State).add_node("a",action).add_edge(START,"a").add_edge("a",END)
            with self.assertRaises(InvalidUpdateError):
                g.compile().invoke({})
        g=StateGraph(State).add_node("a",lambda s:{}).add_edge(START,"a")
        g.add_conditional_edges("a",lambda s:"unknown")
        with self.assertRaises(InvalidUpdateError):
            g.compile().invoke({})

    def test_failed_node_no_state_commit(self):
        def fail(s):
            raise RuntimeError("node failed")
        g=StateGraph(State).add_node("a",lambda s:{"n":1}).add_node("b",fail)
        g.add_edge(START,"a").add_edge(START,"b").add_edge("a",END).add_edge("b",END)
        graph=g.compile()
        frame=graph.start({"n":0})
        with self.assertRaisesRegex(RuntimeError,"node failed"):
            graph.advance(frame)
        self.assertEqual(frame.state,{"n":0})

    def test_incomplete_join(self):
        g=StateGraph(State).add_node("a",lambda s:{}).add_node("b",lambda s:{})
        g.add_node("join",lambda s:{})
        g.add_edge(START,"a").add_conditional_edges("a",lambda s:END)
        g.add_edge(["a","b"],"join").add_edge("join",END)
        with self.assertRaises(GraphDeadlockError):
            g.compile().invoke({})

    def test_agent_parity_and_budget(self):
        calls=(ToolCall.create("c","multiply",{"a":6,"b":7}),)
        def model():
            return FakeChatModel([AIMessage("",tool_calls=calls),AIMessage("42")])
        old=AgentExecutor(model(),[multiply]).invoke("q")
        new=GraphAgent(model(),[multiply]).invoke("q")
        self.assertEqual(old,new)
        with self.assertRaises(AgentLimitError):
            GraphAgent(model(),[multiply],max_steps=1).invoke("q")
