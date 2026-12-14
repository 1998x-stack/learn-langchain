# S18 — Short-term Memory

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Full transcript and model context are different.

ThreadChat persists complete conversation history in checkpointed state. Trim a contiguous suffix of user-started turns with leading system messages retained; tool-call/result groups cannot be split. A pluggable budget estimator is not a provider tokenizer. Extractive previews are explicitly lossy and not injected into prompts.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s18_short_memory.code
python -m s18_short_memory.official # optional parity extra
```

[Implementation](../mini_langchain/persistence/) · [Pinned upstream](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/graph/message.py) · [Acceptance](../docs/architecture/phase-06.md). Default demos use temporary local databases and scripted models, no credentials.
