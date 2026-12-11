# S07 — Execution Protocol

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> One contract, multiple execution modes.

## Mechanism

Batch uses ordered thread-pool results; abatch limits awaits with a semaphore. Native async is optional; worker cancellation cannot stop blocking HTTP. A generator transform can emit incremental chunks; ordinary Lambda buffers. Async generator transforms need a native async implementation for incremental behavior. No provider SSE yet.

![Data flow](images/architecture.svg)

## Run from repository root

```sh
python -m s07_execution.code
python -m s07_execution.official # optional parity extra
python -m unittest discover -s tests -v
```

[Core implementation](../mini_langchain/core/runnable.py) · [Pinned upstream source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/config.py) · [Acceptance contract](../docs/architecture/phase-02.md).

All examples use local calculations or scripted model outputs, never live inference. See the phase tests for error paths and behavior differences.
