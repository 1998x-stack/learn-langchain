# Pinned source mapping — Phase 07

[LangChain agents source](https://github.com/langchain-ai/langchain/tree/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents)

| Source | Teaching counterpart | Boundary |
|---|---|---|
| factory.py | agents/harness.py | graph factory, fixed lifecycle nodes |
| middleware/types.py | agents/middleware.py | synchronous hooks and single-use wrappers |
| middleware/human_in_the_loop.py | committed review node | approve/reject only, versioned barrier |
| structured_output.py | agents/structured.py | JSON text / synthetic tool / explicit native JSON schema wire |

The upstream factory is richer: node-style middleware state updates, async hooks, ToolNode and runtime context, automatic native structured output capability selection and retries. Our fixed graph isolates the contracts, not exact APIs. Official S20 now runs actual create_agent with a scripted BaseChatModel, pinned langchain==1.6.0 (published PyPI release, matching upstream dependency declarations). Official S21/S22 retain lower-level comparisons. ProviderStrategy mirrors the upstream response_format shape with explicit capability opt-in; no live claim.
