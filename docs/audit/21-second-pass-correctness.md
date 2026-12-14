# 21 — Independent second-pass review

Baseline: 272bfa1024cfde02b770cb39491f9010b8ae5691 (PRs #9/#10). Historical live evidence is retained unchanged. This review does not re-run real inference or possess the local raw JSONL.

| Finding | Root cause | Correction |
|---|---|---|
| SP-01 P1 | abort returned an ephemeral status while checkpoint had no pending tasks; resume reported completed | persist aborted marker, clear structured result/approval/join state; old frames without marker retain prior behavior |
| SP-02 P1 | HTTP budget counted successful replies after each task; failures and mid-task overrun were not bounded | reserve at transport admission; shared thread-safe global budget and per-task request cap, separate HTTP and model metrics |
| SP-03 P1 | substring answer scoring, multi-tool label only 5, RAG success overwrote answer correctness with citation membership; tool denominator removed failures and counted unlabeled arguments | version 2 dataset/scoring; require numeric results, tool execution and labeled arguments, relevant cited source and expected answer phrase; exclude skips, retain errors; explicit denominators |
| SP-04 P2 | lexical filter applied after Top-K, so a collision could occupy the only slot | filter eligible documents before ranking cutoff; isolated predicate input |
| SP-05 P2 | smoke raw partial usage could crash summation; perf_counter used as epoch; timeout option ignored, no hard budget | parse usage consistently, report unknown as null, wall timestamp, per-request timeout and shared request budget |
| SP-06 P2 | official adapter silently replaced malformed tool JSON with empty arguments | fail closed with sanitized protocol error; explicit ToolStrategy and strict scalar schema |

Tests: tests/test_second_pass.py plus adjusted previous lexical gate tests. CI must verify current head. Historical scores (8/8 vs 7/8) are **scoring v1**, not comparable to scoring v2. No new live results are claimed; rerun both sides with real iagent credentials before interpreting quality. Numeric and keyword checks are deterministic approximations, not semantic entailment. Exact argument labels may penalize commutative swaps; disclose this rather than infer framework quality. Official tool schemas, memory backends, sampling and framework control flows still differ.

Open follow-up: intermittent agentic RAG AttributeError lacks raw reproducible evidence; do not claim fixed. Lexical filtering is English-oriented and not semantic abstention; expand negative corpus and assess held-out queries. Retry is a separate injectable transport, not automatically enabled by provider configuration. Full SSE adapter, optional embedding provider, cross-DB recovery semantics, report validation before final commit, stronger credential scanning, paired run counterbalancing and exact wire parity remain future work. No production readiness claim.
