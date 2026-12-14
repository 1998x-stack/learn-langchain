# S19 — Long-term Memory

SQLite 持久化 JSON 记忆；层级 Namespace、Key、版本、逻辑删除与词法搜索。相同用户的不同线程可共享记忆；命名空间不等于权限认证。

![机制图](images/architecture.svg)

运行 `python -m s19_long_memory.code`；官方对照 `python -m s19_long_memory.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/checkpoint/langgraph/store/base/__init__.py) · [实现与验收](../docs/architecture/phase-06.md)
