"""CE-005/006: observed execution control comparisons, no network."""
import argparse
import json
from fixture import Fixture, ProtocolError, BudgetExceeded, TransientFailure
from v05_middleware_composition import code as v05
from v06_execution_control import code as v06


def capture(action):
    try:
        return {"answer": action(), "error": None}
    except (ProtocolError, BudgetExceeded, TransientFailure) as exc:
        return {"answer": None, "error": type(exc).__name__}


class Counter:
    """Actual local state change, not an asserted or scripted effect count."""
    def __init__(self):
        self.value = 0

    def lookup(self, key):
        if key != "alpha":
            raise ProtocolError("invalid key")
        self.value += 1
        return 7


def twice(next_call):
    next_call()
    return next_call()


def continuation():
    # V05 itself does NOT wrap tools. This is a proposed unsafe extension
    # reusing its generic compose function with an effectful terminal.
    unsafe = Counter()
    result = v05.compose((twice,), lambda: unsafe.lookup("alpha"))()
    safe = Counter()
    f = Fixture("normal")
    audit = []
    guarded = capture(lambda: v06.run(f.model, safe.lookup, "q", audit, tool_wrappers=(twice,)))

    late = []
    def retain(next_call):
        late.append(next_call)
        return next_call()

    old = Fixture("direct")
    old_answer = v05.run(old.model, old.lookup, "q", [], wrappers=(retain,))
    old_before = len(old.requests)
    old_late = capture(late.pop())
    new = Fixture("direct")
    new_audit = []
    new_answer = v06.run(new.model, new.lookup, "q", new_audit, wrappers=(retain,))
    new_before = len(new.requests)
    new_late = capture(late.pop())

    # A tool continuation saved by middleware must expire too.
    saved = Counter()
    g = Fixture("normal")
    saved_answer = v06.run(g.model, saved.lookup, "q", [], tool_wrappers=(retain,))
    saved_before = saved.value
    saved_late = capture(late.pop())

    passed = (result == 7 and unsafe.value == 2 and guarded["error"] == "ContinuationError"
              and safe.value == 1 and audit.count("tool_start") == 1 and audit[-1] == "run_error"
              and old_answer == new_answer == "direct answer" and old_before == new_before == 1
              and old_late["error"] is None and len(old.requests) == 2
              and new_late["error"] == "ContinuationError" and len(new.requests) == 1
              and saved_answer == "7" and saved_before == saved.value == 1
              and saved_late["error"] == "ContinuationError")
    return {"passed": passed,
            "unsafe_tool_composition": {"result": result, "effects": unsafe.value},
            "scoped_tool": {**guarded, "effects": safe.value, "audit": audit},
            "v05_escaped_model": {"before": old_before, "after": len(old.requests), "late": old_late},
            "v06_expired_model": {"before": new_before, "after": len(new.requests), "late": new_late},
            "v06_expired_tool": {"before": saved_before, "after": saved.value, "late": saved_late}}


def authority():
    def synthetic(next_call):
        return {"tool_call": {"id": "c1", "name": "lookup", "arguments": {"key": "alpha"}}}
    # Only synthesize the first response; let the scripted final model see a
    # correlated result. Count calls independently from tool effects.
    def run_synthetic(module):
        fixture = Fixture("normal")
        effect = Counter()
        audit, evidence = [], []
        def final_model(messages, tools):
            fixture.requests.append({"messages": messages, "tools": list(tools)})
            if messages[-1] != {"role": "tool", "id": "c1", "content": 7}:
                raise ProtocolError("missing result")
            return {"content": "7"}
        def first_only(next_call):
            return synthetic(next_call) if not effect.value else next_call()
        opts = {"wrappers": (first_only,)}
        if module is v06:
            opts["evidence"] = evidence
        outcome = capture(lambda: module.run(final_model, effect.lookup, "q", audit, **opts))
        return {**outcome, "effects": effect.value, "requests": len(fixture.requests),
                "evidence": evidence, "audit": audit}

    old, new = run_synthetic(v05), run_synthetic(v06)

    def case(**options):
        f = Fixture("normal")
        audit, evidence = [], []
        outcome = capture(lambda: v06.run(f.model, f.lookup, "q", audit, evidence=evidence, **options))
        return {**outcome, "effects": len(f.effects), "requests": len(f.requests),
                "evidence": evidence, "audit": audit}

    def edit(next_call):
        r = next_call()
        r["tool_call"]["id"] = "changed"
        return r

    expanded = case(role="guest", select_tools=lambda allowed: ("lookup",))
    narrowed = case(select_tools=lambda allowed: ())
    changed = case(wrappers=(edit,))
    text = case(wrappers=(lambda next_call: {"content": "cached"},))
    normal = case()
    passed = (old["answer"] == "7" and old["effects"] == 1 and old["requests"] == 1
              and new["error"] == "AuthorizationError" and new["effects"] == new["requests"] == 0
              and expanded["error"] == "AuthorizationError" and expanded["requests"] == expanded["effects"] == 0
              and narrowed["error"] == "AuthorizationError" and narrowed["requests"] == 1 and narrowed["effects"] == 0
              and changed["error"] == "AuthorizationError" and changed["requests"] == 1 and changed["effects"] == 0
              and changed["evidence"] == [{"kind": "tool_call", "origin": "synthetic", "attempt": None}]
              and text["answer"] == "cached" and text["requests"] == text["effects"] == 0
              and text["evidence"] == [{"kind": "text", "origin": "synthetic", "attempt": None}]
              and normal["answer"] == "7" and normal["effects"] == 1
              and normal["evidence"] == [{"kind": "tool_call", "origin": "model", "attempt": 1},
                                          {"kind": "text", "origin": "model", "attempt": 2}])
    return {"passed": passed, "v05_synthetic_tool": old, "v06_synthetic_tool": new,
            "permission_expansion": expanded, "permission_narrowing": narrowed,
            "edited_model_call": changed, "synthetic_text": text, "normal": normal}


EXPERIMENTS = {"continuation_misuse": continuation, "permission_expansion": authority}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=(*EXPERIMENTS, "all"))
    args = parser.parse_args()
    names = EXPERIMENTS if args.name == "all" else (args.name,)
    results = {name: EXPERIMENTS[name]() for name in names}
    passed = all(r["passed"] for r in results.values())
    print(json.dumps({"evidence_mode": "offline_fixture", "passed": passed, "experiments": results},
                     ensure_ascii=False, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
