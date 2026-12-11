# S10 — Documents & Splitting

保留文档来源、元数据与原文字符偏移，使用固定字符窗口和重叠；不是 token 切片或递归切片。

![机制图](images/architecture.svg)

运行 `python -m s10_documents.code`；官方对照 `python -m s10_documents.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/documents/base.py) · [验收](../docs/architecture/phase-04.md)
