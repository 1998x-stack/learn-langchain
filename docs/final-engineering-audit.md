# v1.0 curriculum engineering audit

## Release checklist
All eight cumulative phases, 24 sessions, bilingual lessons, diagrams, offline demo entrypoints and source mappings. Main advances only after CI verifies latest head. CI runs Python 3.11/3.12 offline and separate pinned official parity job. Each phase branch retained. No fabricated live evidence.

| Area | Review / evidence |
|---|---|
| Model protocol | transport fixtures; sanitized provider errors; tool history preserved when dynamic tool set empty |
| Runnable | ordered batch, local concurrency, streaming vs buffering, config propagation |
| Tools | strict scalar schemas, correlated messages, bounded loop, errors |
| Retrieval | deterministic lexical hashing; measured ranking; negative rejection weakness explicitly retained |
| Graph | independent snapshots, conflict rejection, barrier, join, task limits |
| Persistence | versioned frames, stale-writer protection, actual child crash with atomic local receipt |
| Harness | lifecycle, routing, approval version and raw envelope, official create_agent parity |
| Integration | parallel retrieval, gated immutable note, checked report, trace redaction, retry |
| Secrets | .env placeholders, ignored DBs/traces, no live logs in CI |
| Reproducibility | stdlib offline; fixed direct versions and Linux Python 3.12 runtime constraints from passing CI |
| Packaging | editable install for parity, standalone lessons run from checkout; no wheel publication claim |

## Open limitations
Teaching scope, not production hardened. No native async graph scheduler, distributed checkpoint/lease, pending-write recovery, full provider streaming, general interrupts, authenticated multi-tenancy, remote exactly-once, complete schema support or comprehensive token accounting. No semantic embedding benchmark; citation membership does not prove entailment. No real API key or live inference experiment was used for release validation. The optional parity environment now uses constraints/parity-py312-linux.txt extracted from the first successful Phase 8 CI run. This pins resolved runtime versions for Linux Python 3.12, not artifact hashes, build dependencies or all platforms. CI runs pip check and logs the resolved environment. No license inferred from inspiration/upstream: repository owner must select license before redistribution. See each phase contract for deviations. Do not interpret v1.0 as production readiness.

## Engineering audit outcome (2026-12-14)

Independently re-verified, not carried over from the phase CI: 24 lessons executed, 114 tests
(94 executed offline, 20 parity), 23 applicable official demos, 5 benchmarks, 7 real crash
boundaries, 17 live provider capabilities, a 16-item live smoke suite and an 8-task paired
mini-vs-official evaluation. Verdict: **PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS**.

| ID | Severity | Status |
|---|---|---|
| AUD-001 transport connection failures were never retried | P1 | fixed + regression test |
| AUD-004 hashed-vector collisions defeated abstention | P1 | fixed + regression test (recall/MRR unchanged) |
| AUD-005 a deterministic failure bricked a durable thread | P1 | fixed + regression test |
| AUD-002 partial usage block discarded a valid completion | P2 | fixed + regression test |
| AUD-003 invalid edge target escaped as `TypeError` | P2 | fixed + regression test |
| AUD-006 verified gateway provider was not selectable | P2 | fixed + regression test |
| AUD-007 `RunFrame.state` externally mutable | P3 | documented limitation |
| AUD-008 intermittent live `AttributeError` in agentic RAG | P2 | open, unreproduced |

New limitations recorded by the audit: the paired live evaluation is n = 1 per task after
correcting its configuration; provider `seed` is not honoured so live answers are not
reproducible; streaming is verified as supported but not implemented in the adapter; the
retrieval index remains lexical. Full evidence: `docs/audit/`.

## Final release gate
`python scripts/verify_release.py` runs the full offline gate and the documentation index
check. `python scripts/verify_curriculum.py` verifies all 24 lesson layouts, 16 phase documents, v1.0 metadata and absence of static official-framework imports in the mini runtime. It is a structural check, not a complete security audit. Runtime and official parity tests remain required.
