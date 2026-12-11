# S07 — Execution Protocol

批处理保持输入顺序；异步用信号量限制并发。普通 Lambda 缓冲上游；Generator 支持逐块输出。同步模型的 async 是线程适配，不是真正原生异步 HTTP；不支持 SSE。

![机制图](images/architecture.svg)

运行：`python -m s07_execution.code`，官方对照：`python -m s07_execution.official`（可选依赖）。

[实现](../mini_langchain/core/runnable.py) · [固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/runnables/config.py) · [阶段验收](../docs/architecture/phase-02.md)
