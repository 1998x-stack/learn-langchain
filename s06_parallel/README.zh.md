# S06 — Parallel & Branch

同一输入分发给多个分支，按注册顺序汇总。条件分支执行首个匹配项。并行 stream 此阶段只返回完整字典。

![机制图](images/architecture.svg)

运行：`python -m s06_parallel.code`，官方对照：`python -m s06_parallel.official`（可选依赖）。

[实现](../mini_langchain/core/runnable.py) · [固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/branch.py) · [阶段验收](../docs/architecture/phase-02.md)
