# S15 — Conditional Routing, Command & Send

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> The next node can be selected at runtime.

A router sees its node's own updates and the previous snapshot. Command combines writes and declared destinations; static edges still fire. Send creates separate tasks with private payloads. A graph agent reuses the S09 message and tool protocols.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s15_routing.code
python -m s15_routing.official # optional parity extra
```

[Core implementation](../mini_langchain/graph/) · [Pinned upstream source](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/types.py) · [Acceptance and differences](../docs/architecture/phase-05.md). All examples are deterministic local computations or scripted model responses.
