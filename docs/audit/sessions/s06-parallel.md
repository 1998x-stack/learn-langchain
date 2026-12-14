# S06 Parallel — audit note

## 1. Learning goal
RunnableParallel fan-out with bounded worker pools.

> RunnableParallel runs branches against the same input; do not mutate shared input. Ordered result mapping is independent of completion order. RunnableBranch selects the first true condition or default. Parallel stream is deliberately buffer

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s06_parallel/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-02.md` and
`docs/architecture/phase-02.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s06_parallel.code` | 3.11.18 | offline | 0 | 139 ms | pass |
| `python -m s06_parallel.code` | 3.11.18 | offline | 0 | 52 ms | pass |
| `python -m s06_parallel.code` | 3.11.18 | offline | 0 | 36 ms | pass |
| `python -m s06_parallel.code` | 3.11.18 | offline | 0 | 36 ms | pass |
| `python -m s06_parallel.code` | 3.12.15 | offline | 0 | 43 ms | pass |
| `python -m s06_parallel.code` | 3.12.15 | offline | 0 | 41 ms | pass |
| `python -m s06_parallel.code` | 3.12.15 | offline | 0 | 40 ms | pass |
| `python -m s06_parallel.code` | 3.12.15 | offline | 0 | 39 ms | pass |
| `python -m s06_parallel.code` | 3.12.15 | offline | 0 | 43 ms | pass |
| `python -m s06_parallel.official` | 3.12.15 | offline | 0 | 2556 ms | pass |
| `python -m s06_parallel.official` | 3.12.15 | offline | 0 | 1128 ms | pass |
| `python -m s06_parallel.official` | 3.12.15 | offline | 0 | 1144 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase02.py`: `test_sequence_and_reverse_pipe`, `test_prompt_model_parser`, `test_config_binding_and_isolation`, `test_parallel_and_branch`, `test_batch_order_errors_and_limit`, `test_stream_is_lazy_and_buffering`, `test_native_async_concurrency`, `test_native_async_stream_and_fallback`, `test_async_exception_and_cleanup`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Branch ordering, worker bound, insertion-order results.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For RunnableParallel fan-out with bounded worker pools the honest answer names one concrete boundary the teaching implementation does not cover.
