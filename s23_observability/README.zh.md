# S23 — Observability & Retry

元数据 Trace、跨线程父子 Span、真实计时、已报告 Token Usage；只重试限定状态的模型传输。

![机制图](images/architecture.svg)

运行 `python -m s23_observability.code`，官方对照 `python -m s23_observability.official`。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/callbacks/manager.py) · [验收](../docs/architecture/phase-08.md)
