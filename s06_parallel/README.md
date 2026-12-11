# S06 — Parallel & Branch

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Fan out, join, or route.

## Mechanism

RunnableParallel runs branches against the same input; do not mutate shared input. Ordered result mapping is independent of completion order. RunnableBranch selects the first true condition or default. Parallel stream is deliberately buffered in this phase.

![Data flow](images/architecture.svg)

## Run from repository root

```sh
python -m s06_parallel.code
python -m s06_parallel.official # optional parity extra
python -m unittest discover -s tests -v
```

[Core implementation](../mini_langchain/core/runnable.py) · [Pinned upstream source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/branch.py) · [Acceptance contract](../docs/architecture/phase-02.md).

All examples use local calculations or scripted model outputs, never live inference. See the phase tests for error paths and behavior differences.
