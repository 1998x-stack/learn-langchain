# S05 — Runnable Sequence

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Connect outputs to inputs.

## Mechanism

Overload | and coerce functions/mappings to runnable objects. Flatten nested sequences. Prompt templates build text or chat messages, then parsers extract text or strict JSON. Unlike upstream PromptValue, our prompt outputs plain str or message list.

![Data flow](images/architecture.svg)

## Run from repository root

```sh
python -m s05_sequence.code
python -m s05_sequence.official # optional parity extra
python -m unittest discover -s tests -v
```

[Core implementation](../mini_langchain/core/runnable.py) · [Pinned upstream source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/base.py) · [Acceptance contract](../docs/architecture/phase-02.md).

All examples use local calculations or scripted model outputs, never live inference. See the phase tests for error paths and behavior differences.
