"""Controlled comparisons using actual V04/V05 implementation functions."""
import argparse
import json
from copy import deepcopy
from fixture import BudgetExceeded, ProtocolError, TransientFailure, Fixture
from v04_lifecycle_hooks import code as v04
from v05_middleware_composition import code as v05


class Probe:
    """Single logical text response, with N initial failed physical attempts."""
    def __init__(self, failures: int):
        self.failures = failures
        self.requests: list[dict] = []

    def model(self, messages, tools):
        self.requests.append({"messages": deepcopy(messages), "tools": list(tools)})
        if len(self.requests) <= self.failures:
            raise TransientFailure("scripted")
        return {"content": "ok"}


def trace(events):
    def wrap(next_call):
        events.append("trace:enter")
        try:
            result = next_call()
        except Exception:
            events.append("trace:error")
            raise
        else:
            events.append("trace:success")
            return result
        finally:
            events.append("trace:exit")
    return wrap


def fallback(next_call):
    try:
        return next_call()
    except TransientFailure:
        return {"content": "fallback"}


def probe(module, failures, *, limit=4, hooks=(), wrappers=None, events=None):
    source = Probe(failures)
    audit = []
    answer = error = None
    fixture = Fixture("normal")
    options = {"hooks": hooks, "max_attempts": limit}
    if module is v05:
        options["wrappers"] = wrappers
    try:
        answer = module.run(source.model, fixture.lookup, "question", audit, **options)
    except (TransientFailure, BudgetExceeded, ProtocolError) as exc:
        error = type(exc).__name__
    return {"answer": answer, "error": error, "status": "failed" if error else "completed",
            "physical_attempts": len(source.requests), "tool_executions": len(fixture.effects),
            "requests": source.requests, "audit": audit, "wrapper_events": list(events or ())}


def order():
    outer, inner = [], []
    a = probe(v05, 1, wrappers=(trace(outer), v05.retry_once(lambda: outer.append("retry"))), events=outer)
    b = probe(v05, 1, wrappers=(v05.retry_once(lambda: inner.append("retry")), trace(inner)), events=inner)
    passed = (a["wrapper_events"] == ["trace:enter", "retry", "trace:success", "trace:exit"]
              and b["wrapper_events"] == ["trace:enter", "trace:error", "trace:exit", "retry",
                                          "trace:enter", "trace:success", "trace:exit"]
              and a["requests"] == b["requests"]
              and all(r["answer"] == "ok" and r["physical_attempts"] == 2 for r in (a, b)))
    return {"trace_outside_retry": a, "retry_outside_trace": b, "passed": passed}


def exception_propagation():
    seen = []
    def observer(event):
        seen.append(event.name)
        if event.name == "logical_model_error":
            raise RuntimeError("observer itself failed")
        return {"content": "ignored fallback"}

    a = probe(v04, 2, hooks=(observer,))
    b = probe(v05, 2, wrappers=(fallback, v05.retry_once()))
    c = probe(v05, 9, wrappers=(lambda next_call: {"content": "cached"},))
    passed = (a["error"] == "TransientFailure" and a["answer"] is None
              and "observer_error" in a["audit"] and seen[-1] == "run_error"
              and a["requests"] == b["requests"] and b["answer"] == "fallback"
              and b["error"] is None and b["physical_attempts"] == 2
              and "logical_model_end" in b["audit"] and "logical_model_error" not in b["audit"]
              and c["answer"] == "cached" and c["physical_attempts"] == 0
              and all(r["tool_executions"] == 0 for r in (a, b, c)))
    return {"hooks_only": a, "wrapper_fallback": b, "short_circuit": c, "observed_hooks": seen, "passed": passed}


def nested_retry():
    one = probe(v05, 3, wrappers=(v05.retry_once(),))
    two = probe(v05, 3, wrappers=(v05.retry_once(), v05.retry_once()))
    capped = probe(v05, 3, limit=3, wrappers=(v05.retry_once(), v05.retry_once()))
    passed = (one["physical_attempts"] == 2 and one["error"] == "TransientFailure"
              and two["physical_attempts"] == 4 and two["answer"] == "ok"
              and capped["physical_attempts"] == 3 and capped["error"] == "BudgetExceeded"
              and capped["answer"] is None
              and all(r["audit"].count("logical_model_start") == 1 and r["tool_executions"] == 0
                      for r in (one, two, capped)))
    return {"one_retry_layer": one, "two_retry_layers": two, "shared_limit_3": capped, "passed": passed}


EXPERIMENTS = {"middleware_order": order, "exception_propagation": exception_propagation,
               "nested_retry": nested_retry}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=(*EXPERIMENTS, "all"))
    args = parser.parse_args()
    names = EXPERIMENTS if args.name == "all" else (args.name,)
    results = {name: EXPERIMENTS[name]() for name in names}
    passed = all(result["passed"] for result in results.values())
    print(json.dumps({"evidence_mode": "offline_fixture", "passed": passed, "experiments": results},
                     ensure_ascii=False, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
