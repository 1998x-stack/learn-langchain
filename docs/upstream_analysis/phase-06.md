# Pinned source mapping — Phase 06

Source baseline [LangGraph d2155000](https://github.com/langchain-ai/langgraph/tree/d2155000d4a94395e27d857937649e8c2ef5c6d9).

| Upstream | Mini implementation | Difference |
|---|---|---|
| libs/checkpoint/langgraph/checkpoint/base/__init__.py | persistence/sqlite.py, codec.py | RunFrame, integer versions, no channel clocks/pending writes |
| libs/checkpoint/langgraph/checkpoint/memory/__init__.py | DurableGraph + SQLiteSaver | Official comparison uses InMemorySaver; mini is file backed |
| libs/checkpoint-sqlite/langgraph/checkpoint/sqlite/__init__.py | persistence/sqlite.py | Independently authored schema, no official DB compatibility |
| libs/langgraph/langgraph/graph/message.py | persistence/short_memory.py | Full transcript vs trimmed model view; explicit turn grouping |
| libs/checkpoint/langgraph/store/base/__init__.py | persistence/store.py | Namespace/key JSON, lexical search, versioned current value |
| local transaction pattern | persistence/effects.py | Atomic local effect + receipt; not arbitrary remote exactly-once |

Official docs: https://docs.langchain.com/oss/python/langgraph/persistence and https://docs.langchain.com/oss/python/langgraph/add-memory . Official comparison dependency remains langgraph==1.3.2. See phase-06 acceptance for exact behavior boundaries.
