# S15 — Conditional Routing, Command & Send

条件边根据节点自身更新路由；Command 更新与跳转同时表达；Send 为同一目标创建多个独立任务。GraphAgent 复用 S09 协议。

![机制图](images/architecture.svg)

运行 `python -m s15_routing.code`；官方对照 `python -m s15_routing.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/types.py) · [实现与验收](../docs/architecture/phase-05.md)
