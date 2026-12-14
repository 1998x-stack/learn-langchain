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
