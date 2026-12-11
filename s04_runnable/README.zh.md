# S04 — Runnable Interface

将函数和模型统一为 Runnable。配置显式传递；不实现官方 ContextVar 隐式继承。

![机制图](images/architecture.svg)

运行：`python -m s04_runnable.code`，官方对照：`python -m s04_runnable.official`（可选依赖）。

[实现](../mini_langchain/core/runnable.py) · [固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/base.py) · [阶段验收](../docs/architecture/phase-02.md)
