# Pinned source mapping — Phase 03

- [Tool base](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/tools/base.py): real framework uses richer schema and validation (Pydantic); mini implementation uses inspect and scalar type checks.
- [Tool conversion](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/tools/convert.py): decorator converts callable into tool. Mini supports only regular synchronous functions.
- [ToolMessage](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/messages/tool.py): call ID correlation and local status.
- [learn-claude-code S01](https://github.com/shareAI-lab/learn-claude-code/tree/448c75bb596917ad196cc1fb7558f459c5c50fdd/s01_agent_loop): model chooses tools, host returns results, loop repeats. Mini adds explicit budgets and error semantics.
- [DeepSeek tool calls](https://api-docs.deepseek.com/guides/tool_calls/) and [thinking mode](https://api-docs.deepseek.com/guides/thinking_mode/): non-thinking mode selected explicitly for bound tool requests; thinking mode requires reasoning replay, deferred.

Official comparison uses langchain-core tools/messages, not an official high-level agent. Graph-backed create_agent belongs in Phase 7.
