# S11 — Embeddings & VectorStore

可替换 Embeddings 接口；稳定哈希词袋是词法基线，不是神经语义向量。余弦检索、元数据过滤、稳定排序与原子批量添加。

![机制图](images/architecture.svg)

运行 `python -m s11_vectorstore.code`；官方对照 `python -m s11_vectorstore.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/vectorstores/in_memory.py) · [验收](../docs/architecture/phase-04.md)
