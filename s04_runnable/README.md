# S04 — Runnable Interface

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> One execution contract.

## Mechanism

A regular function and a chat model have different interfaces. Wrap callables with RunnableLambda and make BaseChatModel inherit Runnable. Explicit config forwarding is a teaching subset of upstream ContextVar-based inheritance.

![Data flow](images/architecture.svg)

## Run from repository root

```sh
python -m s04_runnable.code
python -m s04_runnable.official # optional parity extra
python -m unittest discover -s tests -v
```

[Core implementation](../mini_langchain/core/runnable.py) · [Pinned upstream source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/base.py) · [Acceptance contract](../docs/architecture/phase-02.md).

All examples use local calculations or scripted model outputs, never live inference. See the phase tests for error paths and behavior differences.
