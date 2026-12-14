import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from mini_langchain.observability import TraceRecorder,RetryTransport
from mini_langchain.models.transport import ProviderError
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import AIMessage,Usage
from mini_langchain.persistence import SQLiteStore,CheckpointConflict
from mini_langchain.research import ReportValidationError
from s23_observability.code import experiment as retry_experiment
from s24_integrated.code import build,experiment,scripted_start

class FinalTests(unittest.TestCase):
    def test_retry_bounded(self):
        r=retry_experiment()
        self.assertEqual(r["attempts"],3)
        self.assertEqual(r["requested_delays"],[.2,.4])
        self.assertEqual(r["trace"]["errors"],2)
        for status,expected in [(401,1),(503,2),(None,1)]:
            attempts=[]
            def transport(*args):
                attempts.append(1)
                raise ProviderError("secret",status)
            with self.assertRaises(ProviderError):
                RetryTransport(transport,attempts=2,sleep=lambda _:None)("url",{}, {},1)
            self.assertEqual(len(attempts),expected)

    def test_trace_redaction_and_usage(self):
        from mini_langchain.agents import create_agent
        from mini_langchain.observability import TraceMiddleware
        recorder=TraceRecorder()
        result=create_agent(FakeChatModel([AIMessage("secret answer",usage=Usage(3,4))]),
                            middleware=[TraceMiddleware(recorder)]).invoke("private prompt")
        self.assertEqual(result.answer,"secret answer")
        self.assertNotIn("secret",json.dumps(recorder.rows()))
        self.assertNotIn("private",json.dumps(recorder.rows()))
        self.assertEqual(recorder.summary()["reported_input_tokens"],3)
        self.assertEqual(recorder.summary()["reported_output_tokens"],4)
        with TemporaryDirectory() as root:
            path=Path(root)/"trace.jsonl"
            recorder.write_jsonl(path)
            with self.assertRaises(FileExistsError):
                recorder.write_jsonl(path)

    def test_approve_reject_integrated(self):
        for decision,expected in (("approve",1),("reject",0)):
            with TemporaryDirectory() as root:
                result,rows=experiment(root,decision)
                self.assertEqual(result["notes_before"],0)
                self.assertEqual(result["notes_after"],expected)
                self.assertEqual(result["reopened_status"],"interrupted")
                self.assertEqual(result["final_status"],"completed")
                self.assertEqual(result["citations"],["retrieval#0"])
                self.assertEqual(result["model_calls"],3)
                self.assertEqual(result["tool_calls"],2)
                self.assertEqual(result["trace_segments"][0]["retrieval_spans"],2)
                self.assertEqual(result["trace_segments"][1]["tool_spans"],expected)
                self.assertIsNone(result["trace_segments"][0]["reported_input_tokens"])
                ids={r["span_id"] for r in rows}
                self.assertTrue(all(r["parent_id"] is None or r["parent_id"] in ids for r in rows))
                self.assertNotIn("Cosine similarity",json.dumps(rows))

    def test_report_rejects_fabricated_and_accepts_abstention(self):
        with TemporaryDirectory() as root:
            agent=build(root,FakeChatModel(['{"answer":"fake [missing#0]","status":"answered"}']),TraceRecorder())
            with self.assertRaises(ReportValidationError):
                agent.invoke("q",thread_id="t")
            # Invalid report cannot commit a successful terminal checkpoint.
            snapshot=agent.inspect("t")
            self.assertEqual(snapshot.status,"failed")
            self.assertEqual([t.node for t in snapshot.checkpoint.frame.pending],["finish"])
            aborted,_=agent.abort("t",expected_version=snapshot.checkpoint.version)
            self.assertEqual(aborted.status,"aborted")
        with TemporaryDirectory() as root:
            agent=build(root,FakeChatModel(['{"answer":"INSUFFICIENT_EVIDENCE","status":"insufficient"}']),TraceRecorder())
            _,report=agent.invoke("q",thread_id="t")
            self.assertEqual(report.status,"insufficient")
            self.assertEqual(report.evidence,())

    def test_immutable_note_replay(self):
        with TemporaryDirectory() as root:
            store=SQLiteStore(Path(root)/"mem.sqlite")
            a=store.put_once(("u","notes"),"key",{"text":"approved"})
            self.assertEqual(a,store.put_once(a.namespace,a.key,a.value))
            with self.assertRaises(CheckpointConflict):
                store.put_once(a.namespace,a.key,{"text":"changed"})
            store.delete(a.namespace,a.key)
            with self.assertRaises(CheckpointConflict):
                store.put_once(a.namespace,a.key,a.value)

    def test_same_query_is_not_parallel_research(self):
        from mini_langchain.core.messages import ToolCall,ToolMessage
        with TemporaryDirectory() as root:
            model=FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("s","search_sources",
                {"query":"same","alternate_query":" SAME "}),)),
                AIMessage('{"answer":"INSUFFICIENT_EVIDENCE","status":"insufficient"}')])
            recorder=TraceRecorder()
            run,report=build(root,model,recorder).invoke("q",thread_id="t")
            result=next(m for m in run.messages if isinstance(m,ToolMessage))
            self.assertEqual(result.status,"error")
            self.assertEqual(recorder.summary()["retrieval_spans"],0)
            self.assertEqual(report.status,"insufficient")
