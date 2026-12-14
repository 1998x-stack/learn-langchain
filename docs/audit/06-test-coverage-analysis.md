# 06 — Test coverage analysis

## Inventory actually executed

| Suite | Python 3.11 (no parity deps) | Python 3.12 (parity deps) |
|---|---|---|
| `tests/` | 114 ran, 94 executed, **20 skipped**, 0 failed | 114 ran, **0 skipped**, 0 failed |
| `tests/parity/` | not installed | **20 ran, 0 failed** |

Baseline before this audit: 90 tests (70 executed + 20 skipped) and 20 parity tests.
After this audit: 114 tests (94 executed) and 20 parity tests — **24 new regression tests**
in `tests/test_audit_regressions.py`.

## Per-phase distribution

| Phase | Module | Tests |
|---|---|---|
| 01 | `tests/test_phase01.py` | 9 |
| 02 | `tests/test_phase02.py` | 9 |
| 03 | `tests/test_phase03.py` | 8 |
| 04 | `tests/test_phase04.py` | 6 |
| 05 | `tests/test_phase05.py` | 12 |
| 06 | `tests/test_phase06.py` | 9 |
| 07 | `tests/test_phase07.py` | 11 |
| 08 | `tests/test_phase08.py` | 6 |
| audit | `tests/test_audit_regressions.py` | 24 |
| parity | `tests/parity/test_phase01..08` | 2 + 4 + 1 + 1 + 5 + 3 + 2 + 2 |

## Regression tests added for confirmed defects

| Issue | Tests |
|---|---|
| AUD-001 transient retry | `TransportTransientTests` (4 tests): classification, retry policy, permanent stop, predicate |
| AUD-002 usage tolerance | `UsageToleranceTests` (3 tests): partial/null block keeps the answer and reports `None`; complete block reported; invalid *shape* still fails |
| AUD-003 edge validation | `EdgeValidationTests` (5 tests): list target, join target, join sources, declared destinations, fan-out still works |
| AUD-004 abstention | `LexicalGateTests` (5 tests): tokenizer alignment, unrelated query rejected, punctuation-only query, measured recall preserved, only unrelated candidates dropped |
| AUD-005 durable abort | `AbortRecoveryTests` (4 tests): bricked thread recovered, no pending tool executed, stale/foreign abort rejected, checkpointer required |
| AUD-006 provider config | `ProviderConfigTests` (3 tests): settings resolve without a key, unknown provider fails closed, empty key never dials |

## Coverage gaps that remain (stated, not scored)

1. **No line/branch coverage measurement** is reported. Adding `coverage` would introduce a
   dependency the project deliberately avoids; the tests are behavioural.
2. **No test drives a real provider.** Live paths are exercised by `scripts/run_live_smoke.py`
   and `scripts/run_framework_evaluation.py`, which are opt-in and never in CI, because a
   secret in CI would be a P0 risk.
3. **No concurrency stress test above ~6 threads.** SQLite write serialisation is asserted
   (`test_concurrent_advance_only_one_execution`, plus a 6-thread probe in this audit: one
   `ok`, five `CheckpointConflict`).
4. **No fuzzing.** Adversarial inputs are enumerated by hand in phase 3/5/7 tests.
5. **The intermittent live `AttributeError`** has no reproducing test because it has not been
   reproduced.

## Denominator discipline

Every rate in this audit states its denominator:

- task success `= successes / attempted`, attempted includes errors;
- tool selection `= tasks with the expected tools requested / tasks that expect tools`;
- citation validity `= tasks with a defined validity verdict / tasks with `citations_valid``.

Errors are never silently dropped from a denominator; they appear in `errored`.

## Reproduce

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s tests/parity -v      # needs the parity extra
python scripts/run_all_tests.py --parity
```
