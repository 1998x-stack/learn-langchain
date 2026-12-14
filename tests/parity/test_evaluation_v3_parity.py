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
        self.assertEqual([r["status"] for r in result],["passed"]*16)
        self.assertEqual(paired_summary(result,plan)["both_pass"],8)
