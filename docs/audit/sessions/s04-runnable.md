# S04 Runnable — audit note

## 1. Learning goal
Runnable ABC, invoke/batch/stream boundaries and config.

> A regular function and a chat model have different interfaces. Wrap callables with RunnableLambda and make BaseChatModel inherit Runnable. Explicit config forwarding is a teaching subset of upstream ContextVar-based inheritance.

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s04_runnable/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-02.md` and
`docs/architecture/phase-02.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s04_runnable.code` | 3.11.18 | offline | 0 | 45 ms | pass |
| `python -m s04_runnable.code` | 3.11.18 | offline | 0 | 55 ms | pass |
| `python -m s04_runnable.code` | 3.11.18 | offline | 0 | 39 ms | pass |
| `python -m s04_runnable.code` | 3.11.18 | offline | 0 | 40 ms | pass |
| `python -m s04_runnable.code` | 3.12.15 | offline | 0 | 44 ms | pass |
| `python -m s04_runnable.code` | 3.12.15 | offline | 0 | 45 ms | pass |
| `python -m s04_runnable.code` | 3.12.15 | offline | 0 | 50 ms | pass |
| `python -m s04_runnable.code` | 3.12.15 | offline | 0 | 49 ms | pass |
| `python -m s04_runnable.code` | 3.12.15 | offline | 0 | 47 ms | pass |
| `python -m s04_runnable.official` | 3.12.15 | offline | 0 | 1038 ms | pass |
| `python -m s04_runnable.official` | 3.12.15 | offline | 0 | 1008 ms | pass |
| `python -m s04_runnable.official` | 3.12.15 | offline | 0 | 998 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase02.py`: `test_sequence_and_reverse_pipe`, `test_prompt_model_parser`, `test_config_binding_and_isolation`, `test_parallel_and_branch`, `test_batch_order_errors_and_limit`, `test_stream_is_lazy_and_buffering`, `test_native_async_concurrency`, `test_native_async_stream_and_fallback`, `test_async_exception_and_cleanup`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Nested composition, config copy isolation, empty stream collection.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Runnable ABC, invoke/batch/stream boundaries and config the honest answer names one concrete boundary the teaching implementation does not cover.
