# S14 — Reducers & Channels

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Define how concurrent writes combine.

Default LastValue accepts one write per key per step. Annotated fields use a binary reducer. Multiple writes are merged in stable scheduling order. add_messages replaces explicit matching message IDs, appends new or ID-less messages; message ID differs from tool call ID.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s14_reducers.code
python -m s14_reducers.official # optional parity extra
```

[Core implementation](../mini_langchain/graph/) · [Pinned upstream source](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/channels/binop.py) · [Acceptance and differences](../docs/architecture/phase-05.md). All examples are deterministic local computations or scripted model responses.
