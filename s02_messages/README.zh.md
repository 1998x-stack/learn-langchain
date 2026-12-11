# S02 — Message Protocol

统一消息对象与供应商 wire role。消息元数据不会误传给模型；ToolMessage 仅保留调用 ID，实际工具调用在 Phase 3。官方 type 与 wire role 不完全相同。

运行：在仓库根目录执行 `python -m s02_messages.code`。默认离线，真实调用仅限支持 --live 的入口。

[核心实现](../mini_langchain/core/messages.py) · [官方源码或接口](https://github.com/langchain-ai/langchain/tree/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/messages) · [阶段验收](../docs/architecture/phase-01.md)

![机制图](images/architecture.svg)
