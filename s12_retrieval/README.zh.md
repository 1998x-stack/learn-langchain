# S12 — Retriever & RAG

Retriever 接入 Runnable。Fixed RAG 固定检索一次，Agentic RAG 由模型选择检索工具；保留真实证据，引用校验仅核对 ID，不代表事实支持。

![机制图](images/architecture.svg)

运行 `python -m s12_retrieval.code`；官方对照 `python -m s12_retrieval.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/retrievers.py) · [验收](../docs/architecture/phase-04.md)
