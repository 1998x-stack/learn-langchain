# Pinned source mapping — Phase 07

[LangChain agents source](https://github.com/langchain-ai/langchain/tree/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents)

| Source | Teaching counterpart | Boundary |
|---|---|---|
| factory.py | agents/harness.py | graph factory, fixed lifecycle nodes |
| middleware/types.py | agents/middleware.py | synchronous hooks and single-use wrappers |
| middleware/human_in_the_loop.py | committed review node | approve/reject only, versioned barrier |
| structured_output.py | agents/structured.py | JSON text / synthetic tool; native ProviderStrategy deferred |

The upstream factory is richer: node-style middleware state updates, async hooks, ToolNode and runtime context, native structured output strategies and retries. Our fixed graph isolates the contracts, not exact APIs. Official demos use already pinned langgraph and langchain-core; no unverified full langchain package dependency added.
