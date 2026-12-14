# 17 — Root cause analysis

## AUD-001 — Transport connection failures were never retried (P1)

**Symptom.** A live `agentic_rag` run failed with
`ProviderError: provider connection failed or timed out` on the first attempt, after which the
run raised instead of retrying. `RetryTransport` existed and was wired in, so this looked
impossible.

**Root cause.** `ProviderError` carried only an HTTP `status`. `post_json` raised it with
`status=None` for `URLError`, `TimeoutError` and `OSError`, and `RetryTransport` retried only
when `exc.status in (429, 502, 503, 504)`. `None` is never in that tuple, so the most common
transient failure in practice — a dropped connection — was classified as permanent.

**Why it was not caught.** All transport tests injected `ProviderError` with an explicit
status. No test constructed the *actual* object `post_json` produces for a connection failure,
so the classification path was never exercised.

**Fix.** `ProviderError` gained a `transient` flag. `post_json` sets it for connection,
timeout and OS failures, and for HTTP 408/425/429/500/502/503/504. `RetryTransport.retryable`
accepts `transient or status in RETRYABLE_STATUS`. Authentication (401/403), request-shape
(400/404/422) and response-parsing failures stay permanent.

## AUD-002 — A partial usage block discarded a valid completion (P2)

**Symptom.** A provider response with `"usage": {"prompt_tokens": null, ...}` raised
`ProviderError: invalid or unsupported completion response`. The answer was valid and was
thrown away.

**Root cause.** The adapter built `Usage(usage["prompt_tokens"], usage["completion_tokens"])`
inside the same `try` block that parsed `choices`, and that block converted *any* `KeyError`,
`TypeError` or `ValueError` into a whole-response failure. A metadata defect was escalated to
an answer defect.

**Why.** The response-parsing block was written as "any exception means the response is
unusable", which is right for `choices` and wrong for optional metadata.

**Fix.** `parse_usage(raw, input_key, output_key)` returns `Usage | None`. A malformed or
partial block becomes `None` ("unknown"), never `0` — which would be a fabricated measurement.
`choices` parsing keeps the strict path.

## AUD-003 — Invalid edge targets escaped as a raw `TypeError` (P2)

**Symptom.**

```python
StateGraph(S).add_node("a", f).add_edge(START, ["a", "b"]).compile()
# TypeError: unhashable type: 'list'
```

**Root cause.** `add_edge` appends `end` to `self.edges[start]` without validating it.
`compile()` then calls `target(name)` which does `if name not in names` against a `set`,
raising `TypeError` for an unhashable target. The framework's own error contract
(`GraphCompileError`) was bypassed, so a caller catching graph errors would see an unrelated
exception.

**Fix.** `add_edge` validates source and target types for both the plain-edge and the join
branch; `add_node(destinations=...)` validates declared destinations. Fan-out stays expressed
through `add_conditional_edges` returning a list, which is what the runtime implements.

## AUD-004 — Hashed-vector collisions made every negative query look relevant (P1)

**Symptom.** `benchmarks.retrieval_eval` reported `negative_empty_rate = 0.0` for all nine
chunking × k configurations. A nonsense query always returned chunks.

**Root cause.** `HashEmbeddings` maps each token to
`sha256(token)[:8] % dimension` and **adds** `+1`. Two distinct tokens can map to the same
dimension, and an unsigned collision contributes positively, exactly like a real match. With a
4-token query each component is `0.5` after L2 normalization and an 8-token chunk component is
`1/√8 ≈ 0.354`, so one collision alone yields `≈ 0.177` — measured exactly. The `min_score`
threshold of `0.01` sits far below that noise floor, so no threshold can separate the two cases
for short queries. This was previously described as a "negative rejection weakness"; the audit
established the mechanism.

**Fix.** Cosine similarity over hashed vectors cannot answer "do these texts share a word?".
`VectorStoreRetriever` gained an opt-in exact lexical-overlap gate using a tokenizer that also
splits identifiers, so `tool_call_id` matches a question about a tool call ID. Measured
recall/MRR are unchanged in all nine configurations; `negative_empty_rate` becomes `1.0`.

**Alternatives rejected.** A higher `min_score` trades recall against abstention. Signed
hashing leaves a single collision at `±0.18`, so abstention stays a coin flip. Changing the
corpus or the queries would be fitting the metric.

## AUD-005 — A deterministic failure bricked a durable thread (P1)

**Symptom.** After a permanent node failure the checkpoint stayed at `pending=[model]`.
`resume()` re-ran the failing node and failed again; `invoke()` refused a new turn with
`CheckpointConflict: unfinished agent run; use resume`. The thread was unusable forever.

**Root cause.** Durable execution retries the pending superstep. That is correct for transient
failure and wrong for deterministic failure (invalid structured output, protocol violation,
context budget exhausted, provider configuration error). There was no transition that closes a
run without executing it, so the only escape was deleting the database.

**Fix.** `DurableGraph.replace_frame(thread_id, expected_version, frame)` commits a
caller-repaired frame under the same write lock, requiring `frame.pending == ()` so no node can
run. `AgentHarness.abort(...)` uses it: it re-checks owner and version, appends
`{"error": "run_aborted"}` for any unanswered tool call so `validate_history` stays satisfied,
clears `review`/`decisions`, and returns an `AgentRun` with status `aborted`. No node executes,
so no side effect can occur; a paused approval aborted this way produces zero effects.

## AUD-006 — The verified provider could not be selected (P2)

**Symptom.** `live_model()` accepted only `deepseek`, `openai` and `anthropic`. Capability
verification of the configured gateway was only possible with an ad-hoc script.

**Root cause.** The provider table was written before any provider beyond those three was
verified. Adding an entry without evidence would have been an unverified claim.

**Fix.** After the 17-capability probe, `iagent` was added with `native_json_schema=True`
(explicitly opt-in, as that class demands), reusing `OpenAIChatModel` rather than duplicating
the protocol. The API key resolves from `IAGENT_API_KEY` then `IAUTO_API_KEY` (the Pi Agent
variable) so no secret is duplicated on disk.

## AUD-007 — `RunFrame.state` is externally mutable (P3, not fixed)

**Root cause.** `@dataclass(frozen=True)` freezes attribute rebinding, not the contents of a
`dict`. Node actions get a `deepcopy`, so nodes cannot corrupt the frame, but a caller holding
the frame can. Fixing it means changing the public checkpoint contract to a read-only mapping
(and `dumps_frame`, tests, and any consumer). Documented instead.
