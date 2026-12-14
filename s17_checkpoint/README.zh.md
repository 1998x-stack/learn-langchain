# S17 — Checkpoint & Recovery

每个超步持久化 RunFrame，重启后继续未完成任务。通过 SQLite 写锁与版本检查防止重复推进。独立事务性计数器在真实子进程崩溃后验证本地副作用去重，不等于远程 exactly-once。

![机制图](images/architecture.svg)

运行 `python -m s17_checkpoint.code`；官方对照 `python -m s17_checkpoint.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/checkpoint/langgraph/checkpoint/base/__init__.py) · [实现与验收](../docs/architecture/phase-06.md)
