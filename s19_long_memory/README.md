# S19 — Long-term Memory

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Share selected knowledge across threads.

A file-backed JSON store uses tuple namespaces, keys, monotonic versions, logical deletion and lexical prefix search. Two threads may share a user namespace; unrelated namespaces are excluded from search. Namespace separation is not an authentication system. No automatic memory extraction or vector search.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s19_long_memory.code
python -m s19_long_memory.official # optional parity extra
```

[Implementation](../mini_langchain/persistence/) · [Pinned upstream](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/checkpoint/langgraph/store/base/__init__.py) · [Acceptance](../docs/architecture/phase-06.md). Default demos use temporary local databases and scripted models, no credentials.
