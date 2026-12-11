# Pinned upstream source baseline — 2026-12-11

- [learn-claude-code 448c75bb](https://github.com/shareAI-lab/learn-claude-code/tree/448c75bb596917ad196cc1fb7558f459c5c50fdd): independent mechanism lessons, runnable code and diagrams.
- [LangChain 8026ff07](https://github.com/langchain-ai/langchain/tree/8026ff076cee81e111c2deea4ab9e20d5c254fa7): source reading baseline.
- [LangGraph d2155000](https://github.com/langchain-ai/langgraph/tree/d2155000d4a94395e27d857937649e8c2ef5c6d9): later runtime baseline.
- Parity dependency: langchain-core==1.9.4 ([release](https://pypi.org/project/langchain-core/1.9.4/)); release package and source snapshot are separate reference points, not claimed identical.
- [DeepSeek Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/): default model deepseek-flash. Model selection remains configurable.

## Phase 1 mapping

S01: provider HTTP protocol; no framework yet. S02: langchain_core/messages; compare role/type and content. S03: langchain_core/language_models/chat_models.py and fake_chat_models.py; compare invoke contract and response normalization. Real LangChain additionally implements Runnable, caching, callbacks, tool calling, streaming, rich content and configuration.

These are independently authored teaching implementations, not copied upstream code. Source links are pinned; API docs may change.
