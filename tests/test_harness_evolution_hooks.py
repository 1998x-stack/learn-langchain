"""Historical V04/V05 contracts and controlled experiments."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "harness-evolution"


class HooksAndWrappersTests(unittest.TestCase):
    def cli(self, version, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, str(LAB / "run.py"), version, *args], text=True, timeout=10))

    def experiment(self, name):
        row = json.loads(subprocess.check_output(
            [sys.executable, str(LAB / "experiments.py"), name], text=True, timeout=20))
        self.assertTrue(row["passed"])
        return row["experiments"][name]

    def python(self, source):
        subprocess.run([sys.executable, "-c", source], cwd=LAB, check=True, timeout=10)

    def test_normal_and_transient_request_parity(self):
        for scenario in ("normal", "transient"):
            old = self.cli("v03", "--scenario", scenario)
            for version in ("v04", "v05"):
                row = self.cli(version, "--scenario", scenario)
                for key in ("status", "answer", "requests", "physical_model_attempts",
                            "logical_model_starts", "tool_executions"):
                    self.assertEqual(old[key], row[key], (version, scenario, key))

    def test_rejection_contracts(self):
        for version in ("v04", "v05"):
            for scenario, count in (("hidden", 0), ("malformed", 0), ("duplicate", 1)):
                with self.subTest(version=version, scenario=scenario):
                    row = self.cli(version, "--scenario", scenario)
                    self.assertEqual((row["error"], row["tool_executions"]), ("ProtocolError", count))
                    self.assertEqual(row["audit"][-1], "run_error")
            row = self.cli(version, "--max-steps", "1")
            self.assertEqual((row["error"], row["tool_executions"]), ("BudgetExceeded", 0))

    def test_physical_budget_still_owns_retry(self):
        for version in ("v04", "v05"):
            row = self.cli(version, "--scenario", "transient", "--max-attempts", "3")
            self.assertEqual((row["error"], row["physical_model_attempts"], row["tool_executions"]),
                             ("BudgetExceeded", 3, 1))
            self.assertEqual(row["audit"].count("logical_model_error"), 1)

    def test_observer_registration_order_and_isolation(self):
        self.python("""
from dataclasses import FrozenInstanceError
from fixture import Fixture
from v04_lifecycle_hooks import code as a
from v05_middleware_composition import code as b
for module in (a, b):
    f = Fixture("normal")
    audit, seen = [], []
    def first(e):
        seen.append(("a", e.name, e.attempt))
        try:
            e.name = "changed"
        except FrozenInstanceError:
            raise RuntimeError("observer failure")
    def second(e):
        seen.append(("b", e.name, e.attempt))
        return {"content": "ignored"}
    assert module.run(f.model, f.lookup, "q", audit, hooks=(first, second)) == "7"
    assert len(seen) % 2 == 0
    assert all(x[0] == "a" and y[0] == "b" and x[1:] == y[1:]
               for x, y in zip(seen[::2], seen[1::2]))
    assert audit.count("observer_error") == len(seen)//2
    assert [(e[1], e[2]) for e in seen[::2] if e[1] == "physical_model_start"] == [
        ("physical_model_start", 1), ("physical_model_start", 2)]
""")

    def test_tool_error_has_no_success_event(self):
        self.python("""
from fixture import Fixture
from v04_lifecycle_hooks import code as a
from v05_middleware_composition import code as b
for module in (a, b):
    f = Fixture("normal")
    audit = []
    def broken(key):
        raise LookupError("fixture failure")
    try:
        module.run(f.model, broken, "q", audit)
    except LookupError:
        pass
    else:
        raise AssertionError("original error swallowed")
    assert audit[-3:] == ["tool_start", "tool_error", "run_error"]
    assert "tool_end" not in audit and "run_end" not in audit
""")

    def test_order_counterexample(self):
        result = self.experiment("middleware_order")
        self.assertEqual(result["trace_outside_retry"]["wrapper_events"].count("trace:enter"), 1)
        self.assertEqual(result["retry_outside_trace"]["wrapper_events"].count("trace:enter"), 2)

    def test_exception_and_short_circuit_counterexample(self):
        result = self.experiment("exception_propagation")
        self.assertEqual(result["hooks_only"]["error"], "TransientFailure")
        self.assertEqual(result["wrapper_fallback"]["answer"], "fallback")
        self.assertEqual(result["short_circuit"]["physical_attempts"], 0)

    def test_nested_retry_counterexample(self):
        result = self.experiment("nested_retry")
        self.assertEqual([result[k]["physical_attempts"] for k in
                          ("one_retry_layer", "two_retry_layers", "shared_limit_3")], [2, 4, 3])

    def test_wrapper_does_not_bypass_hidden_tool_validation(self):
        self.python("""
from fixture import Fixture, ProtocolError
from v05_middleware_composition import code
f = Fixture("normal")
def wrapper(next_call):
    return {"tool_call": {"id": "c1", "name": "lookup", "arguments": {"key": "alpha"}}}
try:
    code.run(f.model, f.lookup, "q", [], role="guest", wrappers=(wrapper,))
except ProtocolError:
    pass
else:
    raise AssertionError("hidden tool accepted")
assert f.effects == [] and f.requests == []
""")

    def test_wrapper_wrong_response_type_and_no_retry_for_protocol_error(self):
        self.python("""
from fixture import Fixture, ProtocolError
from v05_middleware_composition import code
f = Fixture("normal")
audit = []
try:
    code.run(f.model, f.lookup, "q", audit, wrappers=(lambda next_call: None,))
except ProtocolError:
    pass
else:
    raise AssertionError("invalid result accepted")
assert f.requests == [] and audit[-2:] == ["logical_model_error", "run_error"]
attempts = []
def bad(messages, tools):
    attempts.append(1)
    raise ProtocolError("nontransient")
try:
    code.run(bad, f.lookup, "q", [], wrappers=(code.retry_once(),))
except ProtocolError:
    pass
else:
    raise AssertionError("unexpected success")
assert len(attempts) == 1
""")


if __name__ == "__main__":
    unittest.main()
