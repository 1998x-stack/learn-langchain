# 16 — Performance analysis

All numbers below were measured on this machine on 2026-12-14. Nothing here is a benchmark
claim about production performance, and no comparison of frameworks is derived from it.

## Offline (fixture) — process wall time per lesson

| Component | Measured |
|---|---|
| 24 lesson processes, Python 3.11, offline | ≈ 2.4 s total (median lesson ≈ 45 ms) |
| Slowest offline lesson | `s17_checkpoint` 469 ms — it spawns a real child process that crashes |
| `s24_integrated` offline | 207 ms — SQLite checkpoint + store + parallel retrieval |
| Full offline unit suite | 114 tests in ≈ 0.51 s (3.11) / 0.44 s (3.12) |
| Parity suite (20 tests) | 0.09 s |
| Failure-injection matrix (7 real crashes) | 514 ms |

## Framework overhead, isolated from the network

The graph and approval comparisons are deterministic and involve no model:

| Check | Mini | Official |
|---|---|---|
| 4-task fan-out/join graph | 3 barrier events, 4 tasks | 4 task events |
| Unapproved effects | 0 | 0 |

No wall-clock framework-overhead number is reported: with 4 tasks the measurement would be
dominated by interpreter start-up and would be noise.

## Live model latency (paired evaluation, n = 16 / 17 calls)

| Metric | Mini | Official |
|---|---|---|
| mean | 380.2 ms | 430.8 ms |
| median | 336.5 ms | 466.0 ms |
| min | 192 ms | 121 ms |
| max | 638 ms | 915 ms |
| p95 (unstable, n < 20) | 627 ms | 649 ms |
| model calls | 16 | 17 |
| reported input tokens | 6 036 | 7 311 |
| reported output tokens | 872 | 1 051 |

Interpretation limits, stated explicitly:

- The difference between 380 ms and 431 ms is **not** framework overhead. Both sides call the
  same endpoint; provider variance and prompt size dominate.
- The token difference is a property of the prompts each framework builds (the official agent
  injects its own tool/schema preamble), not an efficiency claim.
- `p95` with 16 samples is not a stable estimator; the artifact marks it as such.

## Live smoke suite (single sequence, 29 calls)

| Observation | Value |
|---|---|
| Total reported input tokens | 10 354 |
| Total reported output tokens | 1 771 |
| Usage-reporting gaps | 0 |
| Slowest item | `integrated_research_approve`, 2 550 ms including 3 model calls and 2 parallel retrievals |
| Fastest item | `base_chat_model`, 118 ms |

## Budget consumed by this audit

| Activity | HTTP model requests |
|---|---|
| Capability discovery (two passes, first had a harness defect) | 28 |
| Streaming / envelope probes | ≈ 5 |
| Live smoke suite | 29 |
| Reproduction probes | ≈ 14 |
| Official adapter prototypes | ≈ 9 |
| Paired evaluation, first configuration (2 repetitions) | 65 |
| Paired evaluation, corrected configuration | 33 |
| **Total** | **≈ 183 of the 200 budget** |

The budget was treated as a hard cap: the corrected paired run used a single repetition
instead of two so the total stayed inside it. That trade-off is recorded rather than hidden.
