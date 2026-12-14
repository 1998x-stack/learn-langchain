# 05 — Examples execution report

Runner: `python scripts/run_all_examples.py [--official]`
The runner executes each lesson module in a real subprocess. In offline mode it removes
provider credentials from the child environment, so a lesson cannot reach a provider by
accident.

## Python 3.11, offline only

Command: `.venv311/bin/python scripts/run_all_examples.py --offline`
Result: **24 runs, 24 pass, 0 fail, 0 skipped**, total wall time ≈ 2.4 s.

| Session | Exit | Duration | Session | Exit | Duration |
|---|---|---|---|---|---|
| s01_raw_llm | 0 | 63 ms | s13_state_graph | 0 | 60 ms |
| s02_messages | 0 | 29 ms | s14_reducers | 0 | 48 ms |
| s03_chat_model | 0 | 38 ms | s15_routing | 0 | 79 ms |
| s04_runnable | 0 | 34 ms | s16_pregel | 0 | 61 ms |
| s05_sequence | 0 | 27 ms | s17_checkpoint | 0 | 469 ms |
| s06_parallel | 0 | 39 ms | s18_short_memory | 0 | 59 ms |
| s07_execution | 0 | 49 ms | s19_long_memory | 0 | 73 ms |
| s08_tools | 0 | 41 ms | s20_agent_factory | 0 | 52 ms |
| s09_agent_loop | 0 | 43 ms | s21_middleware | 0 | 49 ms |
| s10_documents | 0 | 43 ms | s22_interrupt | 0 | 76 ms |
| s11_vectorstore | 0 | 47 ms | s23_observability | 0 | 44 ms |
| s12_retrieval | 0 | 52 ms | s24_integrated | 0 | 207 ms |

## Python 3.12, offline + official

Command: `.venv312/bin/python scripts/run_all_examples.py --offline --official`
Result: **47 runs, 47 pass, 0 fail, 1 skipped**.

The skip is `s01_raw_llm.official`: that file is an explicit *not applicable* note because S01
teaches the raw HTTP protocol before any framework exists. It is excluded from the
"real upstream comparison coverage" denominator, which is therefore **23 of 24** sessions.

Official demos executed: S02–S24 (23 modules), each exit code 0. Two of them are slower than
the rest because they instantiate real compilation paths: `s13_state_graph.official` ≈ 1.1 s
and `s24_integrated.official` ≈ 0.3 s.

## What "pass" means here

- exit code 0 within the timeout (120 s default), with no traceback on stderr;
- the runner also records `traceback` and `network_error` markers per run, all false;
- it does **not** assert the semantic content of stdout. Content assertions live in the test
  suite, which is why both surfaces are reported.

## Failures observed and their status

| Observation | Status |
|---|---|
| No lesson failed in either environment. | — |
| One intermittent `AttributeError` in a **live** `agentic_rag` run (not part of this report) | open P2 observation, see [08](08-live-inference-results.md) |
| One live `ProviderError: connection failed or timed out` | root cause of AUD-001, fixed |

## Reproduce

```sh
python scripts/run_all_examples.py --offline
python scripts/run_all_examples.py --offline --official
python scripts/run_all_examples.py --session s17_checkpoint --timeout 60
python scripts/run_all_examples.py --failure-report   # not implemented; use the JSON file
```

Each run writes `experiments/framework_evaluation/results/examples-<mode>-py<XY>-<stamp>.json`
with per-run `command`, `python`, `started_at`, `duration_ms`, `exit_code`, `status`,
`stdout_tail`, `stderr_tail` and markers. That directory is git-ignored.
