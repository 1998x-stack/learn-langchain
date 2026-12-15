# V00 — Raw LLM

需求：给定问题得到一次文本响应。直接调用 model(messages, tools)；没有工具、状态图、框架接口、重试。简化协议由 fixture 提供，既有真实 API 示例见 [S01](../../s01_raw_llm/)。

运行：`python harness-evolution/run.py v00`（仓库根目录）。

预期：一次请求、零工具执行、direct answer。不是模型能力评测。新增需求：需要模型获取外部信息，单次文本请求不再满足需求；转入 V01。

[ADR-000](../../docs/decisions/ADR-000.md)
