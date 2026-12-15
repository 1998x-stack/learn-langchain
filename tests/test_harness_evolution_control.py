"""V06 continuation, authority, and evidence contracts."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "harness-evolution"


class ExecutionControlTests(unittest.TestCase):
    def cli(self, version, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, str(LAB / "run.py"), version, *args], text=True, timeout=10))

    def python(self, source):
        subprocess.run([sys.executable, "-c", source], cwd=LAB, check=True, timeout=10)

    def experiment(self, name):
        r = json.loads(subprocess.check_output(
            [sys.executable, str(LAB / "execution_experiments.py"), name], text=True, timeout=20))
        self.assertTrue(r["passed"])
        return r["experiments"][name]

    def test_default_and_retry_parity(self):
        for scenario in ("normal", "transient"):
            a, b = (self.cli(v, "--scenario", scenario) for v in ("v05", "v06"))
            for key in ("answer", "status", "requests", "physical_model_attempts", "tool_executions"):
                self.assertEqual(a[key], b[key])
            self.assertEqual([e["attempt"] for e in b["response_evidence"]],
                             [1, 2] if scenario == "normal" else [2, 4])

    def test_budget_and_protocol_failures(self):
        for args, error, effects in [
            (("--scenario", "transient", "--max-attempts", "3"), "BudgetExceeded", 1),
            (("--scenario", "hidden"), "AuthorizationError", 0),
            (("--scenario", "duplicate"), "ProtocolError", 1),
            (("--scenario", "malformed"), "ProtocolError", 0),
            (("--max-steps", "1"), "BudgetExceeded", 0),
        ]:
            row = self.cli("v06", *args)
            self.assertEqual((row["error"], row["tool_executions"]), (error, effects))
            self.assertEqual(row["audit"][-1], "run_error")

    def test_continuation_counterexample(self):
        r = self.experiment("continuation_misuse")
        self.assertEqual(r["unsafe_tool_composition"]["effects"], 2)
        self.assertEqual(r["scoped_tool"]["effects"], 1)
        self.assertEqual(r["v05_escaped_model"]["after"], 2)
        self.assertEqual(r["v06_expired_model"]["after"], 1)

    def test_authority_counterexample(self):
        r = self.experiment("permission_expansion")
        self.assertEqual(r["v05_synthetic_tool"]["effects"], 1)
        for key in ("v06_synthetic_tool", "permission_expansion", "permission_narrowing", "edited_model_call"):
            self.assertEqual(r[key]["effects"], 0)
        self.assertEqual(r["synthetic_text"]["evidence"][0]["origin"], "synthetic")

    def test_inner_scope_expires_before_outer_returns(self):
        self.python("""
from fixture import Fixture
from v06_execution_control import code as c
f = Fixture("direct")
saved = []
def inner(next_call):
    saved.append(next_call)
    return next_call()
def outer(next_call):
    response = next_call()
    try:
        saved.pop()()
    except c.ContinuationError:
        pass
    else:
        raise AssertionError("inner handler escaped")
    return response
try:
    c.run(f.model, f.lookup, "q", [], wrappers=(outer, inner))
except c.ContinuationError:
    pass
else:
    raise AssertionError("swallowed violation accepted")
assert len(f.requests) == 1
""")

    def test_cross_thread_handler_rejected(self):
        self.python("""
from threading import Thread
from fixture import Fixture
from v06_execution_control import code as c
f = Fixture("direct")
errors = []
def wrapper(next_call):
    def worker():
        try:
            next_call()
        except c.ContinuationError as exc:
            errors.append(type(exc).__name__)
    t = Thread(target=worker)
    t.start()
    t.join()
    return {"content": "fallback"}
try:
    c.run(f.model, f.lookup, "q", [], wrappers=(wrapper,))
except c.ContinuationError:
    pass
else:
    raise AssertionError("cross thread violation accepted")
assert errors == ["ContinuationError"] and not f.requests
""")

    def test_tool_receipt_and_skip(self):
        self.python("""
from fixture import Fixture, ProtocolError
from v06_execution_control import code as c
for wrapper, count in [
    (lambda next_call: c.ToolReceipt("c1", 7), 0),
    (lambda next_call: c.ToolReceipt(next_call().call_id, 7), 1),
]:
    f = Fixture("normal")
    try:
        c.run(f.model, f.lookup, "q", [], tool_wrappers=(wrapper,))
    except ProtocolError:
        pass
    else:
        raise AssertionError("synthetic receipt accepted")
    assert len(f.effects) == count
f = Fixture("normal")
assert c.run(f.model, f.lookup, "q", [], tool_wrappers=(lambda n: n(), lambda n: n())) == "7"
assert len(f.effects) == 1
""")

    def test_tool_failure_after_effect_consumes_permission(self):
        self.python("""
from fixture import Fixture, TransientFailure
from v06_execution_control import code as c
f = Fixture("normal")
effects = []
def broken(key):
    effects.append(key)
    raise TransientFailure("after effect")
try:
    c.run(f.model, broken, "q", [], tool_wrappers=(c.retry_once(),))
except c.ContinuationError:
    pass
else:
    raise AssertionError("retry of tool allowed")
assert effects == ["alpha"]
""")

    def test_model_copied_or_stale_tool_call_rejected(self):
        self.python("""
from copy import deepcopy
from fixture import Fixture
from v06_execution_control import code as c
f = Fixture("normal")
try:
    c.run(f.model, f.lookup, "q", [], wrappers=(lambda n: deepcopy(n()),))
except c.AuthorizationError:
    pass
else:
    raise AssertionError("copy accepted as model tool call")
assert not f.effects
f = Fixture("normal")
saved = []
def stale(n):
    if saved:
        return saved[0]
    saved.append(n())
    return saved[0]
try:
    c.run(f.model, f.lookup, "q", [], wrappers=(stale,))
except c.AuthorizationError:
    pass
else:
    raise AssertionError("previous logical response accepted")
assert len(f.requests) == len(f.effects) == 1
""")

    def test_selection_is_subset_not_permission_grant(self):
        self.python("""
from fixture import Fixture
from v06_execution_control import code as c
for selector in (lambda a: ("lookup", "lookup"), lambda a: ["lookup"], lambda a: ("unknown",)):
    f = Fixture("normal")
    try:
        c.run(f.model, f.lookup, "q", [], select_tools=selector)
    except c.AuthorizationError:
        pass
    else:
        raise AssertionError("bad selection accepted")
    assert not f.requests and not f.effects
""")

    def test_model_repeated_attempts_still_allowed(self):
        self.python("""
from fixture import Fixture
from v06_execution_control import code as c
from experiments import Probe
f = Fixture("direct")
p = Probe(3)
evidence = []
assert c.run(p.model, f.lookup, "q", [], wrappers=(c.retry_once(), c.retry_once()),
             evidence=evidence) == "ok"
assert len(p.requests) == 4 and evidence == [{"kind":"text","origin":"model","attempt":4}]
""")


if __name__ == "__main__":
    unittest.main()
