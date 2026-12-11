# S08 — Tool Abstraction

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> A Python function becomes an action contract.

Inspect typed parameters, infer a JSON Schema, expose descriptions, and validate arguments before execution. The registry resolves names and returns a correlated ToolMessage, including sanitized errors. Scalar types only; strict validation rejects numeric strings and bool-as-int.

![Mechanism](images/architecture.svg)

Run from root:
```sh
python -m s08_tools.code
python -m s08_tools.official # optional parity extra
```

[Source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/tools/base.py) · [Acceptance](../docs/architecture/phase-03.md). The default example uses real local arithmetic, not live inference.
