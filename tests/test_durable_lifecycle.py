import unittest
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict
from mini_langchain.graph import StateGraph, START, END
from mini_langchain.persistence import SQLiteSaver, DurableGraph, CheckpointConflict, RunStatus
from mini_langchain.agents import create_agent
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import AIMessage, ToolCall
from mini_langchain.core.tools import tool

class State(TypedDict):
    n:int

class LifecycleTests(unittest.TestCase):
    def test_failure_event_retry_compare_and_swap(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"cp.sqlite"
            attempts=[]
            def step(s):
                attempts.append(1)
                if len(attempts)<3:
                    raise ValueError("private failure")
                return {"n":s["n"]+1}
            graph=StateGraph(State).add_node("step",step).add_edge(START,"step").add_edge("step",END).compile()
            runtime=DurableGraph(graph,SQLiteSaver(path),graph_revision="v")
            first=runtime.start("t",{"n":0})
            with self.assertRaises(ValueError):
                runtime.advance("t",first.version)
            restarted=DurableGraph(graph,SQLiteSaver(path),graph_revision="v")
            snap=restarted.inspect("t")
            self.assertEqual(snap.status,RunStatus.FAILED)
            self.assertEqual(snap.checkpoint.version,first.version)
            self.assertNotIn("private",repr(snap.event))
            with self.assertRaises(CheckpointConflict):
                restarted.resume("t")
            with self.assertRaises(ValueError):
                restarted.resume("t",retry_event_id=snap.event.event_id)
            again=restarted.inspect("t")
            self.assertNotEqual(snap.event.event_id,again.event.event_id)
            with self.assertRaises(CheckpointConflict):
                restarted.resume("t",retry_event_id=snap.event.event_id)
            done=restarted.resume("t",retry_event_id=again.event.event_id)
            self.assertEqual(done.frame.state["n"],1)
            self.assertEqual(restarted.inspect("t").status,RunStatus.COMPLETED)
            self.assertEqual([e.kind for e in restarted.saver.events("t")],
                             ["created","step_failed","step_failed","retry_committed"])
            self.assertEqual([c.version for c in restarted.saver.history("t")],[0,1])

    def test_approval_preflight_does_not_change_event(self):
        effects=[]
        @tool
        def action(x:int):
            """Record local effect."""
            effects.append(x)
            return x
        with TemporaryDirectory() as root:
            path=Path(root)/"cp.sqlite"
            agent=create_agent(FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("c","action",{"x":3}),)),
                                              AIMessage("done")]),[action],approval_tools=["action"],
                               checkpointer=SQLiteSaver(path))
            p=agent.invoke("q",thread_id="t",user_id="u")
            s=agent.inspect("t",user_id="u")
            self.assertEqual(s.status,RunStatus.INTERRUPTED)
            from mini_langchain.agents.harness import ApprovalError
            with self.assertRaises(ApprovalError):
                agent.resume("t",user_id="u",expected_version=p.version,run_id=p.run_id,decisions={})
            self.assertEqual(agent.inspect("t",user_id="u").event,s.event)
            self.assertEqual(effects,[])
            with self.assertRaises(ApprovalError):
                agent.inspect("t",user_id="v")
            done=agent.resume("t",user_id="u",expected_version=p.version,run_id=p.run_id,decisions={"c":"reject"})
            self.assertEqual(done.status,"completed")
            self.assertEqual(effects,[])
            self.assertEqual(agent.inspect("t",user_id="u").status,RunStatus.COMPLETED)

    def test_legacy_database_and_abort_journal(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"cp.sqlite"
            saver=SQLiteSaver(path)
            graph=StateGraph(State).add_node("step",lambda s:{"n":1}).add_edge(START,"step").add_edge("step",END).compile()
            runtime=DurableGraph(graph,saver,graph_revision="v")
            cp=runtime.start("t",{"n":0})
            with sqlite3.connect(path) as db:
                db.execute("DROP TABLE run_events")
            reopened=DurableGraph(graph,SQLiteSaver(path),graph_revision="v")
            self.assertIsNone(reopened.inspect("t").event)
            self.assertEqual(reopened.inspect("t").status,RunStatus.RUNNING)
            self.assertEqual(reopened.resume("t").frame.state["n"],1)
            self.assertEqual(reopened.inspect("t").status,RunStatus.COMPLETED)

    def test_report_validation_preserves_prior_approved_effect(self):
        from s24_integrated.code import build,scripted_start
        from mini_langchain.observability import TraceRecorder
        from mini_langchain.research import ReportValidationError
        with TemporaryDirectory() as root:
            agent=build(root,scripted_start(),TraceRecorder())
            paused,_=agent.invoke("research",thread_id="t")
            agent=build(root,FakeChatModel(['{"answer":"fake [missing#0]","status":"answered"}']),TraceRecorder())
            with self.assertRaises(ReportValidationError):
                agent.resume("t",expected_version=paused.version,run_id=paused.run_id,decisions={"note1":"approve"})
            snap=agent.inspect("t")
            self.assertEqual(snap.status,RunStatus.FAILED)
            self.assertEqual(len(agent.store.search(("demo","research_notes"))),1)
            with self.assertRaises(CheckpointConflict):
                agent.resume("t")
            aborted,_=agent.abort("t",expected_version=snap.checkpoint.version)
            self.assertEqual(aborted.status,"aborted")
            self.assertEqual(agent.inspect("t").status,RunStatus.ABORTED)
            self.assertEqual(len(agent.store.search(("demo","research_notes"))),1)

    def test_crash_matrix_gate_rejects_misleading_evidence(self):
        from scripts.run_failure_injection import violations
        fake={"crash_exit":71,"pending_after_crash":["tools"],"items_after_first_attempt":1,
              "items_after_replay":1,"duplicate_memory_writes":0,"resumed_status":"completed"}
        errors=violations("memory_before_completion",fake)
        self.assertIn("actual_replay",errors)
        self.assertIn("correlated_success_result",errors)
        fake.update(write_attempts_after_crash=1,write_attempts_after_resume=2,replayed_tool_success=True)
        self.assertEqual(violations("memory_before_completion",fake),[])
