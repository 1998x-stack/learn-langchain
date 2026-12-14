# S16 — Pregel Runtime

Plan → Execute → Update。并行节点读同一快照的独立副本，写入在屏障后合并；显式 Join 与 Send 处理扇出汇聚；RunFrame 为下一阶段持久化预留边界。

![机制图](images/architecture.svg)

运行 `python -m s16_pregel.code`；官方对照 `python -m s16_pregel.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/pregel/main.py) · [实现与验收](../docs/architecture/phase-05.md)
