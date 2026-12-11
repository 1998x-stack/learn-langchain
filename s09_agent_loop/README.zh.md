# S09 — Agent Loop

通过 bind_tools 注册工具协议，模型决定调用，宿主执行并将结果回填；限制模型轮次与工具调用数量，执行前检查重复 ID 和整批预算。DeepSeek 使用非思考模式；Fake 模式中的工具真实执行。

![机制图](images/architecture.svg)

运行 `python -m s09_agent_loop.code`；官方对照 `python -m s09_agent_loop.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/messages/tool.py) · [验收](../docs/architecture/phase-03.md)
