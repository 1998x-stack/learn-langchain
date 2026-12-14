# S21 Middleware — audit note

## 1. Learning goal
Middleware composition, routing and skill selection.

> Before hooks run in registration order; after hooks reverse it. First wrap is outermost, with single-use continuation. ModelRouter and SkillRouter select model and registered tool subset. Hidden tools are denied even if emitted by the model

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s21_middleware/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-07.md` and
`docs/architecture/phase-07.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s21_middleware.code` | 3.11.18 | offline | 0 | 60 ms | pass |
| `python -m s21_middleware.code` | 3.11.18 | offline | 0 | 64 ms | pass |
| `python -m s21_middleware.code` | 3.11.18 | offline | 0 | 51 ms | pass |
| `python -m s21_middleware.code` | 3.11.18 | offline | 0 | 63 ms | pass |
| `python -m s21_middleware.code` | 3.12.15 | offline | 0 | 60 ms | pass |
| `python -m s21_middleware.code` | 3.12.15 | offline | 0 | 53 ms | pass |
| `python -m s21_middleware.code` | 3.12.15 | offline | 0 | 54 ms | pass |
| `python -m s21_middleware.code` | 3.12.15 | offline | 0 | 113 ms | pass |
| `python -m s21_middleware.code` | 3.12.15 | offline | 0 | 53 ms | pass |
| `python -m s21_middleware.official` | 3.12.15 | offline | 0 | 1242 ms | pass |
| `python -m s21_middleware.official` | 3.12.15 | offline | 0 | 981 ms | pass |
| `python -m s21_middleware.official` | 3.12.15 | offline | 0 | 1002 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase07.py`: `test_factory_and_middleware_order`, `test_hidden_tool_cannot_execute`, `test_model_route`, `test_wrapper_cannot_call_twice_or_substitute`, `test_structured`, `test_durable_review_decisions`, `test_approval_both_outcomes`, `test_memory_and_history`, `test_provider_wire_and_dynamic_empty_tools`, `test_non_native_empty_tool_history`, `test_committed_review_recovery_and_mixed_batch`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Middleware cannot expand tools, cannot substitute an approved call.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Middleware composition, routing and skill selection the honest answer names one concrete boundary the teaching implementation does not cover.
