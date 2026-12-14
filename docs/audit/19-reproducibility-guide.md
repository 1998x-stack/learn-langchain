# 19 — Reproducibility guide

## Default: offline, deterministic, no key

```sh
python3.11 -m venv .venv311
python3.12 -m venv .venv312

# offline surface (standard library only)
python scripts/verify_curriculum.py                 # curriculum structure gate
python -m compileall -q mini_langchain
python scripts/run_all_tests.py                      # curriculum + compile + unit tests
python scripts/run_all_examples.py --offline         # all 24 lessons, real subprocesses
python scripts/run_failure_injection.py              # 7 real crash boundaries
python -m unittest discover -s tests -v
```

Official parity (needs the optional extra):

```sh
.venv312/bin/python -m pip install -c constraints/parity-py312-linux.txt -e '.[parity]'
.venv312/bin/python -m pip check
.venv312/bin/python scripts/run_all_tests.py --parity
.venv312/bin/python scripts/run_all_examples.py --offline --official
```

Whole release gate (offline only, no key):

```sh
python scripts/verify_release.py            # writes experiments/.../reports/release-gate.json
python scripts/verify_release.py --no-parity
```

## Opt-in live surface

A real provider key is required. Nothing below runs in CI.

```sh
export LLM_PROVIDER=iagent
# The adapter reads IAGENT_API_KEY, or IAUTO_API_KEY when that is unset.
# Never commit either value and never pass it as a command-line argument.
export IAGENT_BASE_URL=https://iagent.iauto.com/v1
export IAGENT_MODEL=iagent/standard

python scripts/discover_provider_capabilities.py         # 14 requests, capability matrix
python scripts/run_live_smoke.py --live                  # 16 items, ~29 requests
python scripts/run_framework_evaluation.py --live --repetitions 1 --max-model-calls 120
```

Lesson-level live mode (each performs its own calls):

```sh
python -m s01_raw_llm.code --live
python -m s03_chat_model.code --live
python -m s09_agent_loop.code --live
python -m s12_retrieval.code --live
python -m s24_integrated.code --live --db-dir private-research-db
python -m s24_integrated.code --live --resume --db-dir private-research-db
```

Approvals in `s24` are interactive by design: the run pauses and prints the exact raw tool
request; nothing is auto-approved.

## Budget guards

| Guard | Default |
|---|---|
| Per-run subprocess timeout, examples | 120 s (`--timeout`) |
| Live smoke per-item timeout | 180 s |
| Paired evaluation model-call budget | 120 (`--max-model-calls`), run stopped at 33 |
| Retry attempts | 3, backoff 0.2 s → 0.4 s, cap 2 s |
| Agent steps / tool calls | per lesson; harness default 10 / 20 |
| Graph recursion / tasks | 25 supersteps / 256 tasks |

## Artifact locations

| Path | Committed? |
|---|---|
| `experiments/framework_evaluation/reports/` | yes — sanitized summaries |
| `experiments/framework_evaluation/configs/`, `schemas/` | yes |
| `experiments/framework_evaluation/results/` | no — git-ignored raw output |
| `artifacts/` (probe scratch, run id) | no — git-ignored |
| `.venv311/`, `.venv312/` | no — git-ignored |

## Environment matrix actually verified in this audit

| Environment | Offline tests | Examples | Parity |
|---|---|---|---|
| macOS arm64 / Python 3.11.18 / no extra deps | 94 executed, 20 skipped, pass | 24/24 | not installed |
| macOS arm64 / Python 3.12.15 / parity extra | 114 executed, pass | 24 code + 23 official | 20/20 |

Linux / Python 3.12 remains covered by CI only; this audit did not have a Linux host and does
not claim otherwise.

## Determinism notes

- `PYTHONHASHSEED=0` is set for example subprocesses.
- Retrieval embeddings use `sha256`, so they are stable across processes and platforms.
- `seed` is **not** honoured by the gateway (verified `PARTIALLY_SUPPORTED`), so live answers
  are not reproducible. Only fixture answers are.
- Wall-clock values in this audit are single-machine measurements, not benchmarks.
