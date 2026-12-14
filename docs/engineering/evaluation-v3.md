# Evaluation Engine v3

Baseline 2ff50c1. Former ~850-line CLI is now a compatibility entry point to framework_eval, a standalone package, not a runtime dependency.

| Module | Contract |
|---|---|
| dataset | validated task labels and budgets, SHA-256 of exact dataset bytes, counterbalanced trial plan |
| adapters | execute Mini / official framework, emit observations, never score success |
| meter | transport admission and per-task cap; distinct parsed responses, tool batches and execution counts |
| scoring | deterministic pure scoring of observations and labels |
| metrics | scheduled/attempted/error/skip, applicable denominators, matched pair outcome and latency/token deltas |
| journal | exclusive-create JSONL, flush/fsync, metadata events only |
| engine | explicit fixture/live/replay, manifest, persisted rows and report |

```mermaid
flowchart TD
 D[Dataset + hash] --> P[Trial plan]
 P --> C[Controller + budget]
 C --> M[Mini adapter]
 C --> O[Official adapter]
 M --> X[Observation]
 O --> X
 C --> J[Metadata journal]
 X --> S[Independent scorer]
 S --> R[Trial row]
 R --> A[Paired aggregation]
 R --> E[Offline replay]
 E --> S
```

## Scoring and comparison

Exact numeric-only single answers, all numeric results for multi-tool tasks, actual tool execution and labeled order/batches. Commutative operand swaps are allowed in semantic argument accuracy; exact argument accuracy is separate. RAG checks expected answer phrase, relevant source, correlated search evidence and valid citation membership; simple explicit negation rejected, not semantic entailment. Abstention requires exact marker. Structured values must be int (not bool), no extra fields. Errors remain in applicable attempted denominators; skips do not. Pair by task ID/repetition; count both-pass, both-fail, mini-only, official-only, incomplete pairs. No significance claim; repeated tasks are not independent. Order alternates by task index and repetition. Matched transport cap; tool schemas, tool cap, memory backend, structured prompts and sampling differ, not wire equivalent.

## Reproduce

```bash
python scripts/run_framework_evaluation.py --fixture --frameworks mini --repetitions 1
python scripts/run_framework_evaluation.py --fixture --repetitions 1
python scripts/run_framework_evaluation.py --live --repetitions 2 --max-requests 120
python scripts/run_framework_evaluation.py --replay path/to/paired-<id>.jsonl
```

Fixture uses scripted wire replies and actual tools; no credentials, network or fabricated usage. Official dependency only for official trials. Live budget includes failed admissions, timeout <=60s, no implicit retries, auth 401/403 blocks later trials. CLI fails on errors/skips (and any fixture failure); fully executed live quality failure is a measured result. No real model used in this implementation turn.

## Evidence and recovery

Ignored private results directory stores manifest, events, trial rows and report. Rows contain bounded answer (synthetic benchmark), source IDs, arithmetic arguments and scoring evidence; raw search queries, prompts, headers, exception messages omitted from journal. Selected credential strings redacted from observations; redacted/truncated observations cannot pass. Never commit live rows without review. Files exclusive-created and flushed; interruption preserves prior complete rows. Replay validates dataset hash, run ID, plan membership, duplicate rows and format; rescores without model calls. Missing rows reported; malformed final JSONL line rejected. Logs not tamper-proof; fsync overhead affects measured local latency. Historical v1/v2 results cannot be automatically rescored without v3 observations. No automatic experiment resumption or HTTP replay.

Next: larger held-out dataset, stronger grounding labels, exact wire parity, live repeated runs, provider usage reconciliation, artifact integrity and resumable scheduling.

### Official empty-result protocol regression

Pinned LangChain source [`tools/base.py::_format_output` / `_normalize_message_content`](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/tools/base.py) preserves an empty list as valid message content. Mini emits JSON text `[]`. The comparison adapter accepts these two empty representations, while rejecting arbitrary nonempty content blocks. The first paired fixture CI exposed this on the official negative-query trial. Dedicated parity regression uses the actual official search tool and both forms; no scoring threshold was relaxed.
