"""Subprocess tests exercise the historical code, not a reimplementation."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HarnessEvolutionTests(unittest.TestCase):
    def execute(self, version, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, str(ROOT / "harness-evolution/run.py"), version, *args],
            text=True, timeout=10))

    def test_raw_llm(self):
        row = self.execute("v00")
        self.assertEqual((row["answer"], row["physical_model_attempts"], row["tool_executions"]),
                         ("direct answer", 1, 0))

    def test_normal_contract_preserved(self):
        for version in ("v01", "v02", "v03"):
            with self.subTest(version=version):
                row = self.execute(version)
                self.assertEqual((row["status"], row["answer"], row["physical_model_attempts"], row["tool_executions"]),
                                 ("completed", "7", 2, 1))
                self.assertEqual(row["requests"][1]["messages"][-1],
                                 {"role": "tool", "id": "c1", "content": 7})
        self.assertEqual(self.execute("v02")["requests"], self.execute("v03")["requests"])

    def test_hidden_tool_fails_closed(self):
        for version in ("v02", "v03"):
            with self.subTest(version=version):
                row = self.execute(version, "--scenario", "hidden")
                self.assertEqual((row["error"], row["tool_executions"]), ("ProtocolError", 0))
                self.assertEqual(row["requests"][0]["tools"], [])

    def test_duplicate_and_malformed_calls(self):
        for version in ("v01", "v02", "v03"):
            for scenario, count in (("duplicate", 1), ("malformed", 0)):
                with self.subTest(version=version, scenario=scenario):
                    row = self.execute(version, "--scenario", scenario)
                    self.assertEqual((row["error"], row["tool_executions"]), ("ProtocolError", count))

    def test_step_budget_prevents_unconsumable_result(self):
        for version in ("v01", "v02", "v03"):
            row = self.execute(version, "--max-steps", "1")
            self.assertEqual((row["error"], row["tool_executions"]), ("BudgetExceeded", 0))

    def test_v01_has_no_retry(self):
        row = self.execute("v01", "--scenario", "transient")
        self.assertEqual((row["error"], row["physical_model_attempts"]), ("TransientFailure", 1))

    def test_physical_budget_counterexample(self):
        report = json.loads(subprocess.check_output(
            [sys.executable, str(ROOT / "counterexamples/retry_amplification/run.py")],
            text=True, timeout=20))
        self.assertTrue(report["passed"])
        self.assertEqual(report["v03_limit_3"]["audit"].count("physical_model_start"), 3)
        self.assertEqual(report["v03_limit_3"]["audit"].count("physical_model_error"), 2)

    def test_v03_budget_checked_before_transport(self):
        row = self.execute("v03", "--max-attempts", "1")
        self.assertEqual((row["status"], row["physical_model_attempts"], row["answer"]),
                         ("failed", 1, None))
        # The completed read is not rolled back; this is not a transaction system.
        self.assertEqual(row["tool_executions"], 1)


if __name__ == "__main__":
    unittest.main()
