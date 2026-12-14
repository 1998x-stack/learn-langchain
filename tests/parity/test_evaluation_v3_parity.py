import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
try:
    import langchain
except ModuleNotFoundError:
    langchain=None
from framework_eval.dataset import load_dataset,trial_plan
from framework_eval.engine import execute
from framework_eval.journal import AppendLog,Journal
from framework_eval.meter import RequestBudget
from framework_eval.metrics import paired_summary

@unittest.skipIf(langchain is None,"install parity extra")
class EvaluationV3Parity(unittest.TestCase):
    def test_paired_fixture_real_adapters(self):
        ds=load_dataset()
        plan=trial_plan(ds.tasks,1)
        with TemporaryDirectory() as root:
            with AppendLog(Path(root)/"rows.jsonl") as rows,AppendLog(Path(root)/"events.jsonl") as events:
                result=execute(ds.tasks,plan,mode="fixture",budget=RequestBudget(80),run_id="pair",
                               row_log=rows,journal=Journal(events,"pair"))
        self.assertEqual([r["status"] for r in result],["passed"]*16,
                         [(r["trial_id"],r.get("error_category")) for r in result if r["status"]!="passed"])
        self.assertEqual(paired_summary(result,plan)["both_pass"],8)

    def test_empty_tool_result_content_is_valid_evidence(self):
        from framework_eval.adapters import collect_evidence,official_search_tool
        from framework_eval.meter import Meter
        from langchain_core.messages import AIMessage,ToolMessage
        call={"id":"negative","name":"search_knowledge","args":{"query":"zzzquux extraterrestrial argon"},"type":"tool_call"}
        response=official_search_tool(Meter("empty"))[0].invoke(call)
        self.assertIsInstance(response,ToolMessage)
        self.assertEqual(response.content,[])
        history=[AIMessage(content="",tool_calls=[call]),response]
        self.assertEqual(collect_evidence(history),[])
        text_response=ToolMessage(content="[]",tool_call_id="negative")
        self.assertEqual(collect_evidence([history[0],text_response]),[])
        from mini_langchain.models.transport import ProviderError
        bad=ToolMessage(content=[{"type":"text","text":"unrelated"}],tool_call_id="negative")
        with self.assertRaises(ProviderError):
            collect_evidence([history[0],bad])
