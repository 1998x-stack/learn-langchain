# Framework evaluation artifacts

| Path | Content |
|---|---|
| `configs/offline.json` | offline verification configuration |
| `configs/live-smoke.json` | live smoke suite configuration and budget |
| `configs/paired-evaluation.json` | paired mini vs official configuration |
| `schemas/run.schema.json` | JSON schema for one evaluated run record |
| `schemas/task.schema.json` | JSON schema for one evaluation task |
| `schemas/trace.schema.json` | JSON schema for one trace span row |
| `reports/` | sanitized, committed summaries |
| `results/` | raw per-run output, **git-ignored** |

Rules:

- raw output stays local; only sanitized summaries are committed;
- no credential, trace or provider payload containing private data is ever committed;
- every committed report carries the `commit_sha` it was produced from;
- fixture, replay, deterministic and live records are labelled in a `mode` field and are never
  aggregated into the same table.

## v3

See [Evaluation v3 design](../../docs/engineering/evaluation-v3.md). Historical report JSON files are v1/v2 evidence, not v3 results. Current CLI emits private rows, events, manifest and report; replay requires a v3 observation manifest. Fixture execution is offline, not a model quality benchmark.
