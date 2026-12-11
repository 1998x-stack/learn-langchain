# S05 — Runnable Sequence

通过运算符重载组合组件。Prompt 返回字符串或消息列表，而非官方 PromptValue；JSON 解析为完整严格 JSON。

![机制图](images/architecture.svg)

运行：`python -m s05_sequence.code`，官方对照：`python -m s05_sequence.official`（可选依赖）。

[实现](../mini_langchain/core/runnable.py) · [固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/base.py) · [阶段验收](../docs/architecture/phase-02.md)
