# S16 — Pregel Runtime

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Plan, execute, update.

Schedule the next superstep, execute ready nodes on independent copies of the same committed snapshot, then merge writes at a barrier. A list-source join waits for all sources; Send retains independent tasks. RunFrame exposes committed state and pending tasks in memory for Phase 6.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s16_pregel.code
python -m s16_pregel.official # optional parity extra
```

[Core implementation](../mini_langchain/graph/) · [Pinned upstream source](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/pregel/main.py) · [Acceptance and differences](../docs/architecture/phase-05.md). All examples are deterministic local computations or scripted model responses.
