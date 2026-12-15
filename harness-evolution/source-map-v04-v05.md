# V04–V05 source mapping (pinned)

Verified upstream source: [LangChain AgentMiddleware, types.py lines 387–582](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents/middleware/types.py#L387-L582). This is a source-reading comparison, not a runtime parity claim for V04–V05.

| Contract | Lab | Pinned upstream | Existing mini_langchain |
|---|---|---|---|
| Lifecycle | immutable observational Event, ignored return | before_agent/before_model/after_model return state updates (L433–L490) | before_model can transform ModelRequest |
| Model wrapper | fixed-request zero-argument continuation | wrap_model_call takes ModelRequest and handler; allows skip, repeat, request/response modification; first listed outermost (L505–L582) | first outermost, single-use continuation |
| Retry | model-only repeated continuation, shared physical gate | retry is explicitly supported by handler contract | single-use guard, retry strategy must respect that contract |
| Tools | validated internal dispatch, no wrapper | broader tool middleware contract | wrap_tool_call and approval boundary |

Read [current mini middleware](../mini_langchain/agents/middleware.py) and [phase 7 mapping](../docs/upstream_analysis/phase-07.md). The teaching Hook contract is deliberately narrower than upstream hooks. The current mini runtime's single-use wrapper is deliberately stricter than the upstream model-wrapper contract and V05. No implementation is universally superior; the continuation capability and effect boundary determine the appropriate policy.
