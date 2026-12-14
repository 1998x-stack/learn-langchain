# 02 — Architecture audit

## Static architecture (verified by reading every module)

```
core        messages, runnable (LCEL), tools, prompts, parsers
models      base (BaseChatModel/BoundChatModel), config, transport,
            openai/deepseek/anthropic adapters, fake
graph       builder, state (TypedDict -> channels), channels, reducers,
            pregel (RunFrame/CompiledStateGraph), types (START/END/Send/Command), errors
persistence codec (versioned JSON), sqlite (SQLiteSaver/DurableGraph), store,
            short_memory (trim/ThreadChat), effects (IdempotentCounter)
agents      loop (AgentExecutor), graph_agent, harness (AgentHarness),
            middleware, structured, factory (create_agent)
retrieval   documents, loaders, splitters, embeddings, vectorstores,
            retrievers, rag
observability trace, retry
research    agent (ResearchAgent)
```

Dependency direction is acyclic and one-way:

```
core <- models <- retrieval <- research
core <- graph <- persistence <- agents <- research
agents <- observability (middleware protocol only)
```

Checks performed:

| Check | Result |
|---|---|
| Import cycles | none (verified by `python -m compileall` plus a directed import scan) |
| `mini_langchain` importing `langchain`/`langchain_core`/`langgraph` | 0 occurrences, enforced by `scripts/verify_curriculum.py` |
| Third-party runtime dependencies | 0 (`pyproject.dependencies == []`) |
| Duplicated protocol logic | one OpenAI-compatible adapter reused by DeepSeek and the verified gateway |
| Unnecessary abstraction | `JsonStrategy`/`ToolStrategy`/`ProviderStrategy` share one base; `BoundChatModel` is request-local by construction |
| State ownership | graph state is owned by `RunFrame`; the store and the checkpoint DB are separate files and the harness rejects a shared path |

### Static findings

1. `RunFrame` is a frozen dataclass whose `state` field is a plain mutable `dict`. Node
   actions receive a `deepcopy`, so nodes cannot corrupt the frame, but a caller holding
   the frame can. Recorded as P3 limitation (AUD-007), not fixed: making it a read-only
   mapping would change the public checkpoint contract.
2. `AgentLimitError` carries the messages collected so far but no dedicated status field,
   so callers must catch it to distinguish "budget exhausted" from "protocol error".
   Documented behaviour, not changed.

## Runtime architecture — traced call chains

| # | Chain | Traced through |
|---|---|---|
| 1 | raw HTTP → adapter → `AIMessage` | `post_json` → `raw_completion` → `OpenAIChatModel._request` → `from_wire` → `parse_usage` |
| 2 | Runnable → LCEL → model → parser | `RunnableSequence.invoke` → `PromptTemplate.invoke` → `BaseChatModel.invoke` → `StrOutputParser.invoke` |
| 3 | tool schema → call → registry → result | `BaseTool._schema` → `AIMessage.tool_calls` → `validate_history` → `ToolRegistry.execute` → `ToolMessage` |
| 4 | document → split → embed → index → retrieve | `TextSplitter.split_documents` → `HashEmbeddings.embed_query` → `_vector` → `similarity_search_with_score` → `VectorStoreRetriever` |
| 5 | StateGraph → compile → pregel → channel update | `StateGraph.compile` → `CompiledStateGraph.start` → `advance` → `apply_writes` → `_schedule` |
| 6 | RunFrame → SQLite → checkpoint → resume | `DurableGraph.start/advance/resume` → `dumps_frame` / `loads_frame` |
| 7 | create_agent → middleware → model → tools → finish | `AgentHarness.__init__` graph → `model_node` → `wrap_chain` → `tools_node` → `finish` |
| 8 | ModelRequest → SkillRouter → tool selection → execution | `SkillRouter.before_model` → `terminal` subset check → `ToolRegistry.execute` |
| 9 | approval → checkpoint → resume → side effect | `review` node → `resume(decisions=…)` → `tools` node → `wrap_tool_call` |
| 10 | research agent → parallel retrieval → report → citation check | `ResearchAgent._call` → `search_sources` → `RunnableParallel` → `report_from_run` → `check_citations` |
| 11 | TraceRecorder → span → middleware → export | `TraceMiddleware.wrap_model_call` → `TraceRecorder.span` → `write_jsonl` |
| 12 | RetryTransport → provider error → retry decision | `ProviderError.transient` / `status` → `RetryTransport.retryable` |

## Upstream comparison

Compared against `langchain-core==1.9.4`, `langchain==1.6.0`, `langgraph==1.3.2` by running
the official APIs, not by reading documentation.

| Area | Design simplification | Missing feature | Behavioural incompatibility | Functional bug | Documentation inconsistency |
|---|---|---|---|---|---|
| Messages | text-only content | rich content blocks | tool envelope preserved; verified by parity test | none found | none |
| Runnables | explicit config dict | `astream_events`, callbacks | official `batch` returns list, same order | none found | none |
| Tools | scalar parameters only | nested schemas, async tools | official raises on bad args; mini returns a correlated `ToolMessage` error | none found | stated in phase-03 |
| Retrieval | lexical hashing | neural embeddings, ANN | cosine ranking matches official `numpy` computation in parity test | **AUD-004 fixed** | phase-04 previously said abstention was weak without a mechanism; now documented with a gate |
| Graph | BSP runtime, one plan per superstep | async scheduler, cross-graph control | official `updates` stream is per task, mini per barrier — documented | **AUD-003 fixed** | granularity difference now documented |
| Persistence | SQLite, one writer per DB | distributed lease, pending-write recovery | at-most-once per version on both | **AUD-005 fixed** | open limitation stated |
| Harness | explicit nodes, no general interrupt | `interrupt()` API, edited approvals | official `interrupt_before` resumes with `Command(resume=…)`; mini with versioned decisions | none found | stated in phase-07 |
| Observability | metadata-only spans | callbacks, OTel export | none | none found | none |

The comparison is deliberately conservative: an unimplemented official feature is recorded
as a limitation, not as a bug.
