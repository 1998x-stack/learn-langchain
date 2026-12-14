# 12 — Persistence and recovery audit

Runner: `python scripts/run_failure_injection.py`
Method: **real process termination** (`os._exit(71)`) in a child process. No scenario is a
simulated Python exception. Every scenario uses a temporary directory and a local SQLite
effect ledger; no external side effect is performed.

Artifact: `experiments/framework_evaluation/results/failure-injection-<stamp>.jsonl`

## Matrix (7 boundaries)

| # | Boundary | Exit | Checkpoint after crash | Effect after crash | Resume | Duplicate effects | Receipts |
|---|---|---|---|---|---|---|---|
| 1 | before the model call | 71 | v1, pending `[model]` | 0 | completed | 0 | 0 |
| 2 | after the node produced its update, before the barrier commit | 71 | v0, pending `[model]` | 0 | completed | 0 | 1 |
| 3 | after the checkpoint commit | 71 | v2, pending `[]` | 7 | v2, no replay | 0 | 1 |
| 4 | before the tool runs | 71 | v1, pending `[apply]` | 0 | total 7 | 0 | 1 |
| 5 | local effect committed, checkpoint not | 71 | v1, pending `[apply]` | 7 | total 7 | 0 | 1 |
| 6 | approval committed, tool not executed | 71 | v3, pending `[tools]` | 0 | completed, **0 new approval requests** | 0 | 1 |
| 7 | memory written, run not completed | 71 | pending `[tools]` | 1 note | completed, 1 note | 0 | — |

Every scenario: crash exit code is exactly 71, no worker traceback, and the reopened database
is readable by a fresh process.

## What each row actually proves

1. **Row 2 is the important negative result.** The node computed an update, the process died
   before `apply_writes` and the insert, and nothing from that superstep survived: version
   stayed 0 and the node ran again on resume. Durability is at the barrier, not inside a step.
2. **Row 3 proves resume does not replay a committed step.** `resume_replayed_a_committed_step:
   true` in the artifact means the *version advanced during resume itself* (v1 → v2), not that
   the committed node re-ran; the effect count is unchanged and there is exactly one receipt.
3. **Row 5 is the classic "effect without checkpoint" case.** The counter already holds 7 when
   the checkpoint still says pending. Resume re-executes the step; the idempotency receipt
   returns the prior result, so the counter stays 7.
4. **Row 6 proves approval durability.** The review node committed `{"n1": "approve"}`, the
   process died, and `resume()` completed the run **without asking again** and executed the
   tool exactly once.
5. **Row 7 proves memory immutability.** `put_once` is content-addressed; replay finds the
   existing row and returns it. `duplicate_memory_writes: 0`.

## Concurrency and locking (measured, not assumed)

| Probe | Result |
|---|---|
| 6 threads call `advance(thread, 0)` concurrently | exactly one `ok`, five `CheckpointConflict`, final version 1 |
| Read a checkpoint while another thread executes a 2 s node | reader returns immediately (WAL) |
| Start a **different** thread while a node runs | blocked ≈ 1.71 s until the writer commits |
| `SQLiteSaver(":memory:")` | rejected: `use a file-backed SQLite database` |
| Store and checkpoint pointed at the same file | rejected by `AgentHarness.__init__` |

The blocking result is the documented design: `DurableGraph.advance` holds `BEGIN IMMEDIATE`
across the whole superstep, so all checkpoint writers serialise and node code must not write
to the checkpoint database. It is a real throughput limit, not a bug, and it is why the
harness refuses a shared store/checkpoint path.

## Semantics claimed

| Property | Claim | Evidence |
|---|---|---|
| At-most-once per committed version | yes | row 3, concurrency probe |
| At-least-once for a step with an uncommitted effect | yes | rows 2, 5 |
| Exactly-once for a **local SQL effect with a receipt** | yes | `IdempotentCounter`, rows 4–6 |
| Exactly-once for an arbitrary remote action | **no** | not claimed anywhere |
| Durable thread stays usable after a deterministic failure | now yes (AUD-005) | regression test |
| Distributed lease / multi-writer | **no** | serialised writers only |

## Failure modes hardened in this audit

- **AUD-005.** Before the fix, a deterministic node failure (permanent provider error,
  invalid structured output, context-budget violation) left the checkpoint pending forever:
  `resume()` never succeeded and `invoke()` refused a new turn, so the thread was dead.
  `AgentHarness.abort(thread_id, expected_version, user_id)` now commits a repaired frame
  with **no pending tasks**, appends correlated `{"error": "run_aborted"}` tool results so the
  transcript stays valid, and executes no node — therefore no side effect. Verified: a thread
  bricked by a permanent failure accepts a new turn afterwards; an interrupted approval abort
  produces zero effects and leaves `validate_history` satisfied.
- Stale or foreign abort is rejected (`CheckpointConflict` / `ApprovalError`).

## Not implemented (stated)

Pending-write recovery for partially written graphs, checkpoint retention policies,
multi-database transactions, and any remote exactly-once machinery.
