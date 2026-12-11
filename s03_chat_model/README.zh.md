# S03 — ChatModel

通过 BaseChatModel 隔离应用和模型。DeepSeek 复用 OpenAI 兼容协议；Anthropic 独立转换 system prompt 和文本块。FakeChatModel 用固定响应测试。多模态、thinking、工具和流式暂不支持。

运行：在仓库根目录执行 `python -m s03_chat_model.code`。默认离线，真实调用仅限支持 --live 的入口。

[核心实现](../mini_langchain/models/base.py) · [官方源码或接口](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/language_models/chat_models.py) · [阶段验收](../docs/architecture/phase-01.md)

![机制图](images/architecture.svg)
