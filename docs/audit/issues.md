# Issue registry

Audit run: `audit-40a937a-20261214T101246Z` · baseline `40a937a`

Machine-readable source of truth: [issues.json](issues.json). Severity: P0 security/data, P1 core flow or wrong result, P2 boundary/reliability, P3 documentation/quality.

## P1 (3)
### AUD-001 — Transport connection failures were never retried  
- status: **verified** · category: `runtime/reliability` · sessions: `s01_raw_llm`, `s03_chat_model`, `s24_integrated`
- files: `mini_langchain/models/transport.py`, `mini_langchain/observability/retry.py`
- reproduction: Construct ProviderError without a status (as post_json does for URLError/TimeoutError).; Wrap the failing transport in RetryTransport(attempts=3).; Observe one attempt instead of three.
- expected: A transient connection failure is retried with bounded backoff; authentication and parsing failures are not.
- actual: ProviderError(status=None) matched no retryable status, so the first attempt was final.
- root cause: ProviderError carried only an HTTP status; transport-level failures have none.
- fix: Add ProviderError.transient, classify connection/timeout/OS and 408/425/429/500/502/503/504 as retryable.
- regression test: `tests/test_audit_regressions.py::TransportTransientTests`
- remaining risk: Retry counts as separate HTTP requests against a provider budget.

### AUD-004 — Hashed-vector collisions made every negative query look relevant  
- status: **verified** · category: `retrieval/grounding` · sessions: `s11_vectorstore`, `s12_retrieval`, `s24_integrated`
- files: `mini_langchain/retrieval/retrievers.py`, `benchmarks/retrieval_eval.py`, `s12_retrieval/code.py`, `s24_integrated/code.py`
- reproduction: python -m benchmarks.retrieval_eval --gate off; Observe negative_empty_rate = 0.0 for every chunking and k.
- expected: A query sharing no word with the corpus returns no evidence.
- actual: The nonsense query scored 0.176777 against runnable#150 because of one unsigned hash collision.
- root cause: Unsigned feature hashing adds +1 for colliding tokens, so disjoint text still has positive cosine; min_score 0.01 is below the ~0.18 collision noise floor.
- fix: Opt-in exact lexical-overlap gate in VectorStoreRetriever with identifier-splitting tokenizer.
- regression test: `tests/test_audit_regressions.py::LexicalGateTests`
- remaining risk: Lexical only; no synonym or cross-lingual recall. Recall/MRR identical across 9 configurations.

### AUD-005 — A deterministic node failure left a durable thread permanently unusable  
- status: **verified** · category: `persistence/liveness` · sessions: `s17_checkpoint`, `s20_agent_factory`, `s22_interrupt`, `s24_integrated`
- files: `mini_langchain/persistence/sqlite.py`, `mini_langchain/agents/harness.py`
- reproduction: Complete one durable turn.; Start a second turn with a model that always raises.; Observe checkpoint pending()=[model]; resume fails identically; invoke refuses a new turn.
- expected: A run that can never succeed can be closed, and the thread stays usable.
- actual: No transition existed that closes a run without executing it; the only escape was deleting the database.
- root cause: Durable resume always retries the pending superstep; deterministic failures never clear it.
- fix: DurableGraph.replace_frame() plus AgentHarness.abort() with transcript repair, owner and version checks.
- regression test: `tests/test_audit_regressions.py::AbortRecoveryTests`
- remaining risk: abort() is operator-initiated; it does not classify failures automatically.

## P2 (4)
### AUD-002 — A partial provider usage block discarded a valid completion  
- status: **verified** · category: `model-adapter/correctness` · sessions: `s01_raw_llm`, `s03_chat_model`, `s23_observability`
- files: `mini_langchain/core/messages.py`, `mini_langchain/models/openai.py`, `mini_langchain/models/anthropic.py`
- reproduction: Return a valid choices array with usage = {prompt_tokens: null, completion_tokens: 2}.; Call OpenAIChatModel.invoke.
- expected: The answer is returned and usage is reported as unknown.
- actual: ProviderError('invalid or unsupported completion response'); the answer was discarded.
- root cause: Usage construction shared the strict choices-parsing try block and escalated metadata errors.
- fix: parse_usage() returns Usage | None; unknown is never reported as zero.
- regression test: `tests/test_audit_regressions.py::UsageToleranceTests`
- remaining risk: A provider that reports usage under non-standard keys stays unknown.

### AUD-003 — Invalid graph edge targets escaped as a raw TypeError  
- status: **verified** · category: `graph-runtime/validation` · sessions: `s13_state_graph`, `s15_routing`
- files: `mini_langchain/graph/builder.py`
- reproduction: StateGraph(S).add_node('a', f).add_edge(START, ['a','b']).compile()
- expected: GraphCompileError describing the invalid target.
- actual: TypeError: unhashable type: 'list' raised from compile().
- root cause: add_edge appended the target without validating its type; compile() used it as a set member.
- fix: Validate edge source/target, join source/target and declared destinations at construction time.
- regression test: `tests/test_audit_regressions.py::EdgeValidationTests`
- remaining risk: Fan-out must use add_conditional_edges; a list target is now rejected, not supported.

### AUD-006 — The verified gateway provider could not be selected  
- status: **verified** · category: `provider-configuration` · sessions: `s01_raw_llm`, `s03_chat_model`, `s12_retrieval`, `s24_integrated`
- files: `mini_langchain/models/config.py`, `.env.example`
- reproduction: LLM_PROVIDER=iagent python -m s03_chat_model.code --live
- expected: The verified OpenAI-compatible gateway is selectable with native JSON schema support.
- actual: ValueError('unsupported provider').
- root cause: Provider table predates any verified gateway.
- fix: Add iagent via the existing OpenAIChatModel with native_json_schema=True and key-env fallback.
- regression test: `tests/test_audit_regressions.py::ProviderConfigTests`
- remaining risk: The gateway routes iagent/standard to DeepSeek-V4-Flash; capabilities may change without notice.

### AUD-008 — Intermittent AttributeError in a live agentic RAG run  
- status: **open** · category: `unknown` · sessions: `s12_retrieval`
- files: `unknown`
- reproduction: python scripts/run_live_smoke.py --live --only agentic_rag (one occurrence in one run)
- expected: A cited RAG answer.
- actual: AttributeError once; the runner records only the exception type.
- root cause: not established
- fix: Runner now records sanitized error_detail (deepest frame + message); no code change without a reproduction.
- regression test: `none`
- remaining risk: An unreproduced failure in the RAG path remains.

## P3 (1)
### AUD-007 — RunFrame.state is externally mutable inside a frozen dataclass  
- status: **documented** · category: `graph-runtime/encapsulation` · sessions: `s13_state_graph`, `s16_pregel`
- files: `mini_langchain/graph/pregel.py`
- reproduction: frame = graph.start({'xs': []}); frame.state['n'] = 99; graph.advance(frame)
- expected: A frozen frame cannot be mutated by the caller.
- actual: The dict is mutated and the next superstep observes it.
- root cause: frozen=True prevents attribute rebinding, not dict mutation.
- fix: Not fixed: would change the public checkpoint contract to a read-only mapping.
- regression test: `none (documented limitation)`
- remaining risk: A caller that mutates a frame it holds can corrupt its own run.

