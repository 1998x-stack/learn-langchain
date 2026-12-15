# CE-003 — Observe a failure vs recover a failure

Run `python counterexamples/exception_propagation/run.py`.

V04: two transient failures exhaust fixed retry. Observer returns fallback text but return is ignored; on logical_model_error it also raises, which is recorded as observer_error while the original TransientFailure remains.

V05: same two requests, fallback outside retry catches TransientFailure and returns synthetic fallback. Another case short-circuits before transport, zero requests. Both successful return paths are not proof of successful inference or task completion. The experiment verifies exact outcomes and original failure preservation.

An explicit decision-returning error hook could also recover; it is a different contract from the observation-only hook. The evidence does not prove all Hooks incapable of control.
