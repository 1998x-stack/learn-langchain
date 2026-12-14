# S20 — Agent Factory

工厂编译统一图，复用模型、工具、持久化及记忆；RuntimeContext 传递受信任用户范围，支持历史裁剪。

![机制图](images/architecture.svg)

运行 `python -m s20_agent_factory.code`；官方底层对照 `python -m s20_agent_factory.official`。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents/factory.py) · [验收](../docs/architecture/phase-07.md)
