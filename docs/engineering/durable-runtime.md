# Durable Runtime — committed lifecycle journal (v1)

Baseline: 2ff50c1. No new teaching sessions. The graph still owns plan/execute/update; the persistence layer owns checkpoint CAS and lifecycle events; the harness owns user scope, approval and final validation.

```mermaid
stateDiagram-v2
 [*] --> running: create checkpoint
 running --> running: commit barrier
 running --> interrupted: review pending
 interrupted --> running: commit decisions
 running --> failed: node/router/reducer/codec exception
 failed --> running: retry with current event ID
 failed --> failed: retry fails (new event ID)
 running --> completed: terminal barrier
 failed --> aborted: explicit abort
 interrupted --> aborted: explicit abort
 running --> aborted: explicit abort
```

## Storage and concurrency

Existing checkpoints schema and JSON format remain unchanged. A new append-only run_events table has monotonic event_id, thread_id, run_id, checkpoint_version, status, kind and sanitized exception class. A successful checkpoint and its event share one SQLite transaction. A failed graph attempt commits only a failure event referencing the unchanged checkpoint; no node output is committed. The exception is re-raised after journal commit. A failure event is evidence of a caught exception, not proof of no external side effect. Process death/KeyboardInterrupt can leave the prior committed status unchanged; no lease, heartbeat or detection of in-flight work. Database transaction/commit failure itself cannot be reliably journaled in that database.

Inspect reads the latest checkpoint and associated event in one read transaction. Old databases gain the table automatically; old checkpoints without events are inferred from frame shape and the old aborted marker. No historic failure events can be reconstructed. Legacy records are not rewritten. A new run starts a new run_id and keeps monotonically increasing thread checkpoint versions. Invalid user decisions are preflighted; they do not create step failure events. Graph revision and user scope checks remain.

## Recovery contract

`agent.inspect(thread_id, user_id=...)` returns RunSnapshot. On a caught failure, `agent.resume(thread_id, retry_event_id=snapshot.event.event_id, ...)` explicitly retries the exact failed barrier. CAS checks both checkpoint version and the current failure event ID inside the writer transaction, preventing accidental repeated retry after a later failure. Without that ID, resume rejects failed runs. Abort remains versioned and terminal, does not execute tasks, and writes an aborted event atomically. A retry is not automatically safe: all uncommitted tasks may run again; remote effects need idempotency/reconciliation. No task-level pending writes in this increment.

The review boundary commits decisions before tools; generic runtime resume stops at configured interrupt nodes. Harness review advance is a trusted internal interface; external callers must use versioned resume. Direct access to the database is not a security boundary. Prior status 'completed' for already-written invalid legacy reports cannot be repaired retrospectively.

## Report validation

ResearchAgent final_validator checks prospective result inside the finish node before success is committed. Failed validation leaves pending finish and FAILED status. Retrying deterministic validation without a change is not a repair: abort and submit a fresh question. Approved notes already written to a separate store remain durable; they are not rolled back or represented as verified report facts. A future outbox/staging design can defer note publication until report acceptance, but must explicitly change approval semantics. No distributed transaction, task-level pending writes, lease, or exactly-once guarantee.

## Compatibility and verification

Public resume of FAILED runs now requires retry_event_id (intentional safety change); interrupted and crash recovery without a recorded failure retain prior paths. Direct DurableGraph.resume on configured interrupt nodes returns the paused checkpoint. Old frame formats and phase branches remain. Tests cover reopen, two failed attempts at same version, stale retry ID, approval preflight, old DB migration, invalid report + committed note, cumulative subprocess crash matrix. All fixture evidence is local/offline.

## Crash matrix evidence correction

Previous crash runner returned exit 0 regardless of results and the memory replay reconstructed an agent with no original tool. It now fails CI on violated invariants, records an fsynced local fixture-model completion witness, kills the actual child immediately after its committed barrier, snapshots effects before recovery, and reopens the exact approved memory tool. Two actual write attempts must produce one stored item and a successful correlated ToolMessage. A prior committed barrier must not repeat its model witness. These are controlled subprocess experiments, not arbitrary exactly-once claims.
