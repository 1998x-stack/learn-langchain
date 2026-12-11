# S01 — Raw LLM Call

一次模型调用是一切的起点。观察原生 JSON 请求、响应、finish_reason 和 usage；注入传输层后无需 API key 即可测试。此阶段不实现重试或流式。

运行：在仓库根目录执行 `python -m s01_raw_llm.code`。默认离线，真实调用仅限支持 --live 的入口。

[核心实现](../mini_langchain/models/openai.py) · [官方源码或接口](https://api-docs.deepseek.com/api/create-chat-completion/) · [阶段验收](../docs/architecture/phase-01.md)

![机制图](images/architecture.svg)
