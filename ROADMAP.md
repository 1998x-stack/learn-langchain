# Roadmap

Each phase is a cumulative branch. Main advances only after verification. Status in README records implemented scope; CI is the evidence.

| Phase branch | Sessions | Acceptance |
|---|---|---|
| phase-01-model-abstraction | S01 raw_llm; S02 messages; S03 chat_model | Offline wire contracts, provider translation, opt-in live |
| phase-02-runnable-lcel | S04 runnable; S05 sequence; S06 parallel; S07 execution | Composition, config propagation, concurrency, streaming boundaries |
| phase-03-tools-agent-loop | S08 tools; S09 agent_loop | Validated schema, tool IDs, errors, step bounds |
| phase-04-retrieval-rag | S10 documents; S11 vectorstore; S12 retrieval | Metadata, deterministic retrieval, citation evidence |
| phase-05-graph-runtime | S13 state_graph; S14 reducers; S15 routing; S16 pregel | Compile validation, cycles, concurrent-write conflict, superstep barrier |
| phase-06-persistence-memory | S17 checkpoint; S18 short_memory; S19 long_memory | SQLite restart, thread isolation, namespaced store, replay semantics |
| phase-07-agent-harness | S20 agent_factory; S21 middleware; S22 interrupt | Graph factory, middleware order, approval resume, validated output |
| phase-08-integrated-framework | S23 observability; S24 integrated | Local traces, parity, fault injection, research agent |

## Release gate

1. Read pinned source and identify a mechanism.
2. Implement minimal code without importing official framework in mini_langchain.
3. Document supported and unsupported behavior; provide demo and failure cases.
4. Run offline tests and optional upstream parity tests. Record live results only if actually run.
5. Preserve phase branch; advance main only on green validation. No fabricated traces or measurements.

## Current implementation

Phases 01–08 implemented (CI is verification evidence). All 24 sessions are present. See docs/final-engineering-audit.md for limitations and release gate. Phase 04 uses a lexical hashing baseline instead of a neural embedding provider to keep offline reproduction dependency-free.

## Engineering audit (2026-12-14)

Baseline `40a937a`. Branch `audit/live-experiment-framework-evaluation`.

| Outcome | Detail |
|---|---|
| Verdict | PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS |
| Offline surface | 24/24 lessons, 114 tests (94 executed), 23/23 official demos, 5 benchmarks |
| Crash injection | 7 real `os._exit` boundaries, 0 duplicate effects, 0 unapproved effects |
| Live provider | 17 capabilities verified, 16-item smoke suite, 8-task paired evaluation |
| Fixed defects | 3 × P1, 3 × P2 (see `docs/audit/issues.json`) |
| Open items | 1 × P3 encapsulation, 1 unreproduced intermittent live failure |

Entry points: `scripts/run_all_tests.py`, `scripts/run_all_examples.py`,
`scripts/run_failure_injection.py`, `scripts/discover_provider_capabilities.py`,
`scripts/run_live_smoke.py`, `scripts/run_framework_evaluation.py`,
`scripts/verify_release.py`. Evidence index: `docs/audit/README.md`.

## Post-curriculum engineering

Evaluation v3 and durable lifecycle journal: [design and boundaries](docs/engineering/README.md). No additional teaching sessions; task-level pending writes, leases and live v3 reruns remain separate milestones.

## Harness architecture evolution (separate research track)

Priority: independently derive Hooks, Middleware and Extensions, not add more production features. V00–V06 implemented; historical branches `research/harness-evolution-v00-v03` and `research/harness-evolution-v04-v05`, `research/harness-evolution-v06`; verify via CI. [Lab roadmap](harness-evolution/README.md) · [Counterexamples](counterexamples/README.md) · [ADRs](docs/decisions/README.md). V07–V09 remain planned. Task-level pending writes remain a separate deferred milestone.
