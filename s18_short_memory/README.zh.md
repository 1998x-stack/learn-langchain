# S18 — Short-term Memory

线程内保留完整历史；模型上下文仅裁剪完整轮次，保护工具请求/结果配对。默认预算是估算，支持注入计数器；抽取式摘要仅用于查看，不自动写入提示词。

![机制图](images/architecture.svg)

运行 `python -m s18_short_memory.code`；官方对照 `python -m s18_short_memory.official`（需可选依赖）。[固定源码](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/graph/message.py) · [实现与验收](../docs/architecture/phase-06.md)
