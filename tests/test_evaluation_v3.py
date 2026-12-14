import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from framework_eval.dataset import load_dataset,trial_plan,TASKS_FILE
from framework_eval.scoring import evaluate_answer,_arguments_ok
from framework_eval.metrics import paired_summary
from framework_eval.meter import Meter,RequestBudget
from framework_eval.engine import execute,replay
from framework_eval.journal import AppendLog,Journal,write_json,read_rows
from framework_eval import OBSERVATION_VERSION
from unittest.mock import patch

class EvaluationV3Tests(unittest.TestCase):
    def test_dataset_validation_and_counterbalance(self):
        ds=load_dataset()
        plan=trial_plan(ds.tasks,2)
        self.assertEqual(len(plan),32)
        self.assertEqual([p["framework"] for p in plan[:4]],["mini","official","official","mini"])
        self.assertEqual([p["framework"] for p in plan[16:18]],["official","mini"])
        with TemporaryDirectory() as root:
            path=Path(root)/"dataset.json"
            raw=json.loads(TASKS_FILE.read_text())
            raw["tasks"].append(raw["tasks"][0])
            path.write_text(json.dumps(raw))
            with self.assertRaises(ValueError):
                load_dataset(path)

    def test_numeric_and_commutative_labels(self):
        ds=load_dataset()
        self.assertFalse(evaluate_answer(ds.tasks[0],"not 51")["success"])
        self.assertTrue(evaluate_answer(ds.tasks[0],"51")["success"])
        self.assertFalse(evaluate_answer(ds.tasks[3],"5 or 20")["success"])
        self.assertTrue(evaluate_answer(ds.tasks[3],"5 and 20")["success"])
        meter=Meter("x")
        meter.tool_exec("add",{"a":3,"b":2},True)
        self.assertTrue(_arguments_ok(ds.tasks[2],meter))
        self.assertFalse(_arguments_ok(ds.tasks[2],meter,commutative=False))

    def test_mini_fixture_end_to_end_and_replay(self):
        ds=load_dataset()
        plan=trial_plan(ds.tasks,1,("mini",))
        with TemporaryDirectory() as root:
            path=Path(root)/"run.jsonl"
            write_json(path.with_suffix(".manifest.json"),{"run_id":"r","mode":"fixture",
                "dataset_sha256":ds.sha256,"observation_version":OBSERVATION_VERSION,"plan":plan})
            with patch("framework_eval.meter.post_json",side_effect=AssertionError("unexpected network")):
                with AppendLog(path) as rows,AppendLog(path.with_suffix(".events.jsonl")) as events:
                    results=execute(ds.tasks,plan,mode="fixture",budget=RequestBudget(60),run_id="r",
                                    row_log=rows,journal=Journal(events,"r"))
            self.assertEqual([r["status"] for r in results],["passed"]*8)
            self.assertTrue(all(r["network_requests"]==0 for r in results))
            events=read_rows(path.with_suffix(".events.jsonl"))
            self.assertEqual([e["sequence"] for e in events],list(range(1,len(events)+1)))
            self.assertNotIn("ORCHID",json.dumps(events))
            report=replay(path,ds)
            self.assertEqual(report["summary"]["mini"]["success_rate"],1)
            self.assertEqual(report["missing_trials"],0)
            with path.open("a") as file:
                file.write(json.dumps(results[0])+"\n")
            with self.assertRaises(ValueError):
                replay(path,ds)

    def test_paired_statistics_keep_errors_and_exclude_skips(self):
        ds=load_dataset()
        plan=trial_plan(ds.tasks[:2],1)
        rows=[{**p,"status":status} for p,status in zip(plan,["passed","error","skipped","passed"])]
        result=paired_summary(rows,plan)
        self.assertEqual((result["attempted_pairs"],result["incomplete_pairs"],result["mini_only"]),(1,1,1))
        self.assertEqual(result["paired_success_difference"],1)
