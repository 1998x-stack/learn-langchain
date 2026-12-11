# S09 — Agent Loop

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> The model decides, the runtime executes.

Bind schemas without mutating a model. Preserve raw JSON tool arguments and IDs across turns. Validate history, preflight each batch against budgets, execute sequentially, and return tool results before the next model call. DeepSeek uses explicit non-thinking tool mode. Fake mode scripts model decisions but executes real local tools.

![Mechanism](images/architecture.svg)

Run from root:
```sh
python -m s09_agent_loop.code
python -m s09_agent_loop.official # optional parity extra
```

[Source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/messages/tool.py) · [Acceptance](../docs/architecture/phase-03.md). Add --live with a configured DeepSeek/OpenAI key to attempt real inference; no live result is claimed. The official example uses official message/tool primitives, not create_agent.
