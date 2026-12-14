# 00 — Executive summary

## Verdict

**PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS.**

All offline surfaces, all 24 lessons, the official parity suite and the failure-injection
matrix pass. Six defects were confirmed, fixed and covered by regression tests. The live
provider was verified cap by cap and exercised end to end; the paired framework comparison
was executed with real inference. No P0 issue remains open. Open limitations are listed in
[20-final-acceptance.md](20-final-acceptance.md).

## What this audit actually executed

| Surface | Result | Class |
|---|---|---|
| Curriculum structure gate | 8 phases / 24 sessions / 0 runtime deps | deterministic |
| Offline unit tests (Python 3.11) | 114 ran, 94 executed, 20 parity skipped, 0 failed | fixture |
| Offline unit tests (Python 3.12) | 114 ran, 0 skipped, 0 failed | fixture |
| Official parity tests (Python 3.12) | 20 ran, 0 failed | fixture |
| All 24 lesson `code.py` (3.11) | 24 / 24 exit 0 | fixture |
| All lessons + 23 `official.py` (3.12) | 47 / 47 exit 0, 1 documented *not applicable* | fixture |
| Benchmarks (retrieval, graph, persistence, harness, integrated) | all exit 0, 3 crash trials at exit 71 | fixture / replay |
| Failure injection, 7 crash boundaries, real `os._exit` | 0 duplicate effects, 0 unapproved effects | deterministic |
| Provider capability probes | 17 capabilities, 14 HTTP requests | live |
| Live smoke suite | 16 items, 15 pass, 1 unreproduced intermittent error | live |
| Paired mini vs official evaluation | 8 tasks × 2 frameworks = 16 runs, 33 model calls | live |

## Confirmed defects (all fixed)

| ID | Severity | Title |
|---|---|---|
| AUD-001 | P1 | Transport connection failures were never retried |
| AUD-002 | P2 | A partial provider `usage` block discarded a valid completion |
| AUD-003 | P2 | Invalid graph edge targets escaped as a raw `TypeError` |
| AUD-004 | P1 | Hashed-vector collisions made every negative query look relevant |
| AUD-005 | P1 | A deterministic node failure left a durable thread permanently unusable |
| AUD-006 | P2 | The verified gateway provider could not be selected at all |

Ranking rationale: AUD-001 and AUD-004 change observable results on real workloads (a
transient network blip surfaced as a hard failure; a retrieval system that cannot abstain
fabricates evidence). AUD-005 is a liveness defect that makes a durable feature unusable
after one deterministic error. AUD-002, AUD-003 and AUD-006 are correctness/robustness
defects with clear reproduction.

## Most important measured findings

1. **The gateway is OpenAI-compatible for everything this curriculum needs** — chat
   completions, system and multi-turn messages, single and multiple function calls,
   tool-result continuation, SSE streaming, `json_object`, strict `json_schema`,
   structured error bodies, and an embeddings endpoint (1024 dimensions). `seed` is only
   partially deterministic, and the served model name differs from the requested one.
2. **The mini framework's abstention defect had a mechanical root cause.** Hashing distinct
   tokens into 512 unsigned dimensions means two disjoint texts can share a dimension. The
   negative benchmark query scored `0.176777` against a chunk with zero shared words — one
   collision in a 8-token normalized vector. An exact lexical-overlap gate fixes it with
   **identical recall/MRR across all nine chunking × k configurations**.
3. **The paired comparison is close and honest.** On the same provider, model, prompts,
   tools and step bounds: task success 1.000 (mini) vs 0.875 (official), tool selection
   1.000 vs 1.000, tool argument accuracy 0.600 vs 0.600, model calls 16 vs 17, reported
   tokens 6 906 vs 8 362. The single difference is one stochastic abstention outcome at
   n = 1 per task. This is not evidence that one framework is better.
4. **Durability behaves as documented.** Across 7 real process crashes, the checkpoint
   either never advanced or advanced exactly once, the local effect ledger produced zero
   duplicates, and an approval committed before a crash was never re-requested.

## What is explicitly not claimed

- No production readiness, no security sandbox, no distributed exactly-once.
- No semantic embedding quality: the retrieval index is a lexical baseline.
- No statistical significance: the paired evaluation is n = 1 per task after the fix, and
  the earlier two-repetition run is reported separately with its own configuration defect.
- No live evidence for the optional parity environment on Linux; CI remains the authority
  for that matrix.
