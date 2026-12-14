# 08 — Live inference results

Artifact: `experiments/framework_evaluation/results/live-smoke-<stamp>.jsonl`
Runner: `python scripts/run_live_smoke.py --live`
Provider `iagent`, model `iagent/standard`, endpoint `https://iagent.iauto.com/v1`.
Every item below made real HTTPS calls. No fixture response is counted as live.

## Suite result: 16 items, 15 pass, 1 intermittent failure

| Item | Status | Model calls | Input tokens | Output tokens | Duration |
|---|---|---|---|---|---|
| raw_http | PASS | 1 | 36 | 4 | 129 ms |
| base_chat_model | PASS | 1 | 36 | 5 | 118 ms |
| multi_turn | PASS | 1 | 66 | 44 | 403 ms |
| runnable_sequence | PASS | 1 | 36 | 21 | 213 ms |
| runnable_parallel | PASS | 2 | 70 | 24 | 152 ms |
| tool_call_single | PASS | 2 | 714 | 79 | 431 ms |
| tool_calls_multiple | PASS | 2 | 913 | 151 | 706 ms |
| agent_loop | PASS | 3 | 1 387 | 152 | 1 074 ms |
| fixed_rag | PASS | 1 | 289 | 167 | 817 ms |
| agentic_rag | **FAIL (AttributeError)** | 2 | 1 210 | 166 | 840 ms |
| graph_agent | PASS | 2 | 714 | 86 | 445 ms |
| thread_memory | PASS | 2 | 106 | 62 | 500 ms |
| agent_harness_structured | PASS | 2 | 794 | 90 | 491 ms |
| structured_tool_strategy | PASS | 2 | 860 | 120 | 588 ms |
| structured_provider_strategy | PASS | 2 | 730 | 174 | 899 ms |
| integrated_research_approve | PASS | 3 | 2 393 | 426 | 2 550 ms |

Totals: **29 model calls, 10 354 reported input tokens, 1 771 reported output tokens,
0 usage-reporting gaps** (every call returned a usage block).

## The one failure, reported as found

`agentic_rag` raised `AttributeError` once. It was **not reproduced** in 11 subsequent
executions of the same component (10 in a loop, 1 standalone), all of which returned a
correct cited answer. No provider error was involved.

Status: **open P2 observation, not a confirmed defect.** The runner now records
`error_category` plus a sanitized `error_detail` (deepest frame and message) so a
recurrence is directly diagnosable. It is *not* claimed to be fixed.

## Answers observed (live, truncated)

| Item | Model answer |
|---|---|
| base_chat_model | `PONG` |
| multi_turn | recognises `LEMON` from history |
| agent_loop | `20` after `add` then `multiply` |
| fixed_rag | cites `[retrieval#0]` |
| thread_memory | `ORCHID` from the previous turn |
| structured_provider_strategy | native `json_schema` produced the validated object |
| integrated_research_approve | `answered` report with citation `retrieval#0`, one approved note stored |

## Reliability observations

- One live `agentic_rag` run failed with `ProviderError: provider connection failed or timed
  out` before the retry fix; that is the trigger for AUD-001. After the fix, a transient
  connection failure is retried with bounded backoff.
- Provider latency varied from 118 ms to 2 550 ms for whole multi-call items; single calls
  ranged roughly 120–900 ms. No latency SLA is claimed.
- The served model is `DeepSeek-V4-Flash` behind the `iagent/standard` alias. Framework
  overhead cannot be separated from provider variance in a single-run experiment.
