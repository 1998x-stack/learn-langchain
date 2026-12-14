# S17 — Checkpoint & Recovery

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> A process is disposable; committed state is not.

Persist a versioned RunFrame at each barrier. Resume pending tasks after restart. A database-wide SQLite writer transaction serializes execution/commit; stale versions fail. A separate SQL counter and receipt demonstrate atomic local effect deduplication after an actual subprocess crash. Remote effects require their own idempotency contract.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s17_checkpoint.code
python -m s17_checkpoint.official # optional parity extra
```

[Implementation](../mini_langchain/persistence/) · [Pinned upstream](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/checkpoint/langgraph/checkpoint/base/__init__.py) · [Acceptance](../docs/architecture/phase-06.md). Default demos use temporary local databases and scripted models, no credentials.
