# Upstream reading: Runnable contracts

Pinned source root: https://github.com/langchain-ai/langchain/tree/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core

| Source | Teaching counterpart | Deliberate simplification |
|---|---|---|
| runnables/base.py | Runnable, Lambda, Sequence, Parallel, Generator | No serialization, callback manager, schema introspection, streaming parallel fan-in |
| runnables/config.py | ensure_config, merge_configs, RunnableBinding | Explicit rather than implicit ContextVar inheritance |
| runnables/branch.py | RunnableBranch | First-match invoke, buffered streaming |
| runnables/passthrough.py | RunnablePassthrough | Identity only |
| prompts, output_parsers | PromptTemplate, ChatPromptTemplate, parsers | No PromptValue, partial JSON or template schema |
| language_models/chat_models.py | BaseChatModel | Synchronous provider adapter; generic execution fallback |

Base Runnable default streaming wraps invoke. A sequence preserves streaming only when downstream transforms can consume incremental input. The mini implementation uses explicit iterator pipelines; upstream includes richer chunk aggregation, callback/config propagation, and streaming fan-in. See phase-02.md for the exact contract. Source snapshot and installed parity release are distinct references.
