# Pinned source mapping — Phase 05

Source snapshot: [LangGraph d2155000](https://github.com/langchain-ai/langgraph/tree/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph). Optional parity dependency: [langgraph==1.3.2](https://pypi.org/project/langgraph/1.3.2/). Source snapshot and release package are distinct research and execution baselines.

| Upstream path | Teaching implementation | Scope |
|---|---|---|
| graph/state.py | graph/builder.py, state.py | TypedDict channel inference, compile, topology validation |
| channels/last_value.py | graph/channels.py | Single writer per barrier |
| channels/binop.py | graph/channels.py | Binary aggregate, explicit identity |
| graph/message.py | graph/reducers.py | Explicit message ID replacement |
| types.py | graph/types.py | Local Send and Command(update, goto) |
| pregel/main.py | graph/pregel.py | Plan, execute, update via node-edge task queue |
| pregel/_loop.py | RunFrame + advance | Committed in-memory barrier only |

The official runtime schedules actors using channels and triggers; the mini runtime uses explicit edges plus join-arrival sets to expose the same bulk-synchronous state visibility principle. It does not replicate channel version clocks, scheduler internals, durable writes, native async or interrupts. Official docs: https://docs.langchain.com/oss/python/langgraph/pregel . See phase-05 acceptance for exact deviations.
