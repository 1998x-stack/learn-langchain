# S22 — Approval & Structured Output

审批请求与决定分开持久化，绑定版本、Run ID 和原始调用；拒绝不执行工具。JSON 文本和虚拟输出工具两种严格标量校验策略，不宣称原生 Provider Schema。

![机制图](images/architecture.svg)

运行 `python -m s22_interrupt.code`；官方底层对照 `python -m s22_interrupt.official`。[固定源码](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents/middleware/human_in_the_loop.py) · [验收](../docs/architecture/phase-07.md)

另有 ProviderStrategy：显式启用 OpenAI-compatible adapter 的 native_json_schema 后发送 JSON Schema 请求；本阶段只通过 transport fixture 验证协议，不宣称 DeepSeek 默认支持或真实在线约束效果。
