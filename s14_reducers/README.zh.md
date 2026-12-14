# S14 — Reducers & Channels

默认字段同轮只能写一次；Annotated Reducer 定义合并行为。add_messages 按显式消息 ID 替换，否则追加；与 tool_call_id 不同。

![机制图](images/architecture.svg)

运行 `python -m s14_reducers.code`；官方对照 `python -m s14_reducers.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/channels/binop.py) · [实现与验收](../docs/architecture/phase-05.md)
