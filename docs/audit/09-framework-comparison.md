# 09 — Paired framework comparison (live)

Runner: `python scripts/run_framework_evaluation.py --live --repetitions 1`
Dataset: `datasets/framework_evaluation/tasks.json` (8 hand-labelled tasks, 9 categories)
Artifacts: `paired-<stamp>.jsonl` (per-run rows) and `paired-<stamp>.report.json`

## Controlled variables

| Variable | Value on both sides |
|---|---|
| Provider / endpoint / model | `iagent` / `https://iagent.iauto.com/v1` / `iagent/standard` |
| HTTP payload | identical JSON built by the same `to_wire` shape; the official group wraps it in a thin `BaseChatModel` |
| System prompts | identical strings from one table |
| Tool names, descriptions, docstrings | identical (`add`, `multiply`, `search_knowledge`) |
| Step bound | `maximum_steps` model turns; official `recursion_limit = 2·steps + 2` |
| Tool bound | mini caps at `3·steps` so the turn bound is what binds; official has no separate tool cap |
| Retrieval backend | the same `InMemoryVectorStore` with the same lexical gate |
| Timeout | 60 s |

Recorded uncontrolled variables: provider routing and server latency; sampling is left at
provider defaults on both sides because the mini adapter exposes no temperature/seed
surface; official tool schemas are derived from pydantic signatures.

## Headline table (authoritative run, n = 1 per task per framework)

| Metric | Mini LangChain | Official LangChain | Difference |
|---|---|---|---|
| Task success rate | 1.000 (8/8) | 0.875 (7/8) | +0.125 mini |
| Exact match rate | 0.625 | 0.500 | +0.125 mini |
| Agent completion rate | 1.000 | 1.000 | 0 |
| Structured output validity | 1.000 | 1.000 | 0 |
| Citation validity rate | 1.000 | 0.500 | +0.500 mini |
| Correct tool selection rate | 1.000 (5/5) | 1.000 (5/5) | 0 |
| Tool argument accuracy | 0.600 (3/5) | 0.600 (3/5) | 0 |
| Model calls | 16 | 17 | +1 official |
| Tool executions | 10 | 13 | +3 official |
| Reported input tokens | 6 036 | 7 311 | +1 275 official |
| Reported output tokens | 872 | 1 051 | +179 official |
| Usage-known model calls | 16 / 16 | 17 / 17 | 0 |
| Model latency mean | 380 ms | 431 ms | +51 ms official |
| Model latency median | 337 ms | 466 ms | +129 ms official |
| Model latency min / max | 192 / 638 ms | 121 / 915 ms | — |

The `p95` values in the artifact (627 ms / 649 ms) are flagged unstable: 16 and 17 samples.

## Per-task outcomes

| Task | Category | Mini | Official |
|---|---|---|---|
| t01_basic_answer | basic_llm | pass, exact | pass, exact |
| t02_structured_total | structured_output | pass, `{total: 7}` | pass, `{total: 7}` |
| t03_single_tool | single_tool | pass, `add(2,3)` | pass, `add(2,3)` |
| t04_multi_tool | multi_tool | pass, both tools | pass, both tools |
| t05_agent_loop | agent_loop | pass, `20` | pass, `20` |
| t06_rag_citation | rag | pass, valid citation | pass, valid citation |
| t07_negative_abstain | negative | pass, `INSUFFICIENT_EVIDENCE` | **fail** — answered without a valid corpus citation |
| t08_memory_second_turn | memory | pass, `ORCHID` | pass, `ORCHID` |

## Deterministic local comparison (no model, no network)

| Check | Mini | Official |
|---|---|---|
| Fan-out + join graph: node tasks executed | 4 | 4 |
| Fan-out + join graph: final total | 29 | 29 |
| Effects before approval | 0 | 0 |
| Effects after approval/resume | 1 | 1 |
| **Unapproved effects** | **0** | **0** |

Stream granularity differs and is documented rather than scored: mini emits one event per
BFS barrier (3 events for this graph), LangGraph's `updates`/`debug` streams emit per task
(4 events) and expose no per-barrier event.

## An earlier run and why it was replaced

A first pass used `--repetitions 2` but configured two things inconsistently:

1. the mini retrieval tool was registered as `mini_search_knowledge` while the official tool
   was `search_knowledge`, which made tool-selection scoring non-comparable;
2. the mini tool-call cap was set equal to the step cap, so on `t07` the mini loop raised
   `AgentLimitError` where the official loop kept going.

Both were experiment-design defects, not framework defects. That run is kept as evidence
(mini 15/16 runs, official 16/16, 65 model calls) and the fixed configuration was
re-executed. The authoritative numbers above come from the fixed configuration.

## Interpretation limits

- n = 1 per task per framework after the fix. One task differs, and it is a stochastic
  abstention outcome, so **no claim that mini is better** is made.
- Tool-argument accuracy is 0.600 on both sides for the same reason: one task's second tool
  received the operands in a different order than the label expects. Identical on both sides,
  so it reflects model behaviour, not framework behaviour.
- Token differences reflect the prompt the framework builds, not efficiency claims.
