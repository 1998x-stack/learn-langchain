# 15 — Observability audit

## Verified properties

| Property | Evidence |
|---|---|
| Span kinds allowlisted | only `agent`, `model`, `tool`, `retrieval`, `transport_attempt`, `report`; anything else raises |
| No user text in spans | `test_trace_redaction_and_usage` asserts neither the answer nor the prompt appears in the exported rows |
| Parent closure | `integrated_eval` asserts every `parent_id` is `null` or the id of another row in the same export |
| Real durations | `duration_ns` measured with `perf_counter_ns` from a per-recorder origin |
| Error status | an exception inside `span()` sets `status="error"` and re-raises |
| Tool outcome | `ToolMessage.status` captured as `span.outcome` |
| Usage honesty | `summary()` sums only spans with both token fields present; returns `None` when none are known |
| Export overwrite guard | `write_jsonl` opens with mode `x` |
| Cross-thread parents | retrieval spans in `RunnableParallel` workers receive an explicit `parent_id` |
| Bounded memory | spans accumulate in a list owned by the recorder; one recorder per invocation segment |

## Measured output (fixture, integrated evaluation)

```
trace_segments:
  approve: spans=6 errors=0 model_spans=2 tool_spans=1 retrieval_spans=2
           transport_attempts=0 usage_known_model_spans=0 input_tokens=null output_tokens=null
  reject : spans=3 errors=0 model_spans=1 tool_spans=0 retrieval_spans=0
```

`input_tokens = null` with `usage_known_model_spans = 0` is the correct representation: the
scripted fake model reports no usage, and the recorder must not report `0`.

## Live trace summary

The live smoke suite recorded `usage_known_model_spans` equal to `model_spans` for every item
with a real provider response — the gateway reports usage on non-streamed completions. Streamed
usage was not captured because the adapter does not stream; the capability probe separately
observed that `stream_options.include_usage` was ignored by the gateway
(`usage_in_stream: false`).

## Retry observability (AUD-001)

`RetryTransport` records one `transport_attempt` span per attempt when a recorder is attached.
`python -m s23_observability.code` demonstrates 3 attempts with delays `[0.2, 0.4]` and two
`status="error"` spans before the successful third. After the AUD-001 fix, a
`ProviderError(transient=True)` follows the same path, so transient connection failures are
now visible as multiple attempts instead of a single hard failure.

## Gaps

1. No OpenTelemetry export, no sampling policy, no metrics endpoint.
2. Spans are in-memory until explicitly exported; a crash loses the trace. The checkpoint keeps
   the run state, not the trace.
3. `TraceRecorder` is per invocation segment: correlating the pre-interrupt and post-resume
   segments relies on the caller keeping both recorders, as `s24_integrated` does.
4. Set-of-spans ordering is by `start_ns` then `span_id`; it is deterministic but not a total
   causal order.
