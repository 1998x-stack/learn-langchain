# Engineering audit — index

This directory is the evidence trail for the 2026-12-14 audit of `learn-langchain`.
Every number below was produced by a command in `scripts/` and is reproducible;
no result in this directory is estimated or carried over from an earlier CI run.

| Document | Contents |
|---|---|
| [00-executive-summary.md](00-executive-summary.md) | verdict, what changed, what is still open |
| [01-repository-baseline.md](01-repository-baseline.md) | environment, commit, branch, run id, CI baseline |
| [02-architecture-audit.md](02-architecture-audit.md) | static + runtime architecture and upstream comparison |
| [05-examples-execution-report.md](05-examples-execution-report.md) | all 24 lessons + official demos, real exit codes |
| [06-test-coverage-analysis.md](06-test-coverage-analysis.md) | test inventory, denominators, gaps |
| [07-provider-capability-matrix.md](07-provider-capability-matrix.md) | 17 real protocol probes against the gateway |
| [08-live-inference-results.md](08-live-inference-results.md) | live smoke suite, tokens, latency, failures |
| [09-framework-comparison.md](09-framework-comparison.md) | paired mini vs official LangChain/LangGraph |
| [10-retrieval-evaluation.md](10-retrieval-evaluation.md) | recall/MRR and the abstention defect |
| [11-graph-runtime-audit.md](11-graph-runtime-audit.md) | supersteps, joins, limits, granularity |
| [12-persistence-recovery-audit.md](12-persistence-recovery-audit.md) | crash injection matrix and at-most-once semantics |
| [13-agent-harness-audit.md](13-agent-harness-audit.md) | middleware, approval, structured output |
| [14-security-audit.md](14-security-audit.md) | fail-closed checks and what is *not* a boundary |
| [15-observability-audit.md](15-observability-audit.md) | spans, redaction, usage honesty |
| [16-performance-analysis.md](16-performance-analysis.md) | measured latency and call counts, no benchmark claims |
| [17-root-cause-analysis.md](17-root-cause-analysis.md) | why each defect happened |
| [18-engineering-fixes.md](18-engineering-fixes.md) | the diff-level fix for each issue |
| [19-reproducibility-guide.md](19-reproducibility-guide.md) | exact commands, offline and live |
| [20-final-acceptance.md](20-final-acceptance.md) | gate-by-gate acceptance status |
| [issues.md](issues.md) / [issues.json](issues.json) | issue registry |
| [sessions/](sessions/) | one audit note per lesson, S01–S24 |

Supporting artifacts:

- `experiments/framework_evaluation/reports/` — sanitized capability matrix and paired report.
- `experiments/framework_evaluation/configs/` — experiment configuration.
- `experiments/framework_evaluation/schemas/` — result record schema.
- Raw per-run JSON/JSONL stays in `experiments/framework_evaluation/results/`, which is git-ignored.

## Evidence classes

Every result is labelled with one of:

| Class | Meaning |
|---|---|
| `fixture` | scripted model responses, real local execution of everything else |
| `replay` | recorded provider payloads replayed through the real adapters |
| `live` | a real HTTPS request to the configured provider |
| `deterministic` | no model involved at all |

Fixture and live numbers are never mixed in the same table.

## Second-pass review

[21 — Correctness and evaluation integrity](21-second-pass-correctness.md): scoring v2, durable abort, transport request budgets and pre-Top-K filtering. Historical v1 live metrics are preserved, not reinterpreted as v2.

[Post-audit engineering: Evaluation Engine v3 and Durable Runtime](../engineering/README.md). New scoring and lifecycle contracts supersede relevant implementation details, not historical experimental evidence.
