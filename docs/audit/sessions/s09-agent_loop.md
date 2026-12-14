# S09 Agent Loop — audit note

## 1. Learning goal
Bounded model-driven tool loop with protocol validation.

> Bind schemas without mutating a model. Preserve raw JSON tool arguments and IDs across turns. Validate history, preflight each batch against budgets, execute sequentially, and return tool results before the next model call. DeepSeek uses ex

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s09_agent_loop/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-03.md` and
`docs/architecture/phase-03.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s09_agent_loop.code` | 3.11.18 | offline | 0 | 60 ms | pass |
| `python -m s09_agent_loop.code` | 3.11.18 | offline | 0 | 72 ms | pass |
| `python -m s09_agent_loop.code` | 3.11.18 | offline | 0 | 53 ms | pass |
| `python -m s09_agent_loop.code` | 3.11.18 | offline | 0 | 53 ms | pass |
| `python -m s09_agent_loop.code` | 3.12.15 | offline | 0 | 62 ms | pass |
| `python -m s09_agent_loop.code` | 3.12.15 | offline | 0 | 55 ms | pass |
| `python -m s09_agent_loop.code` | 3.12.15 | offline | 0 | 61 ms | pass |
| `python -m s09_agent_loop.code` | 3.12.15 | offline | 0 | 57 ms | pass |
| `python -m s09_agent_loop.code` | 3.12.15 | offline | 0 | 59 ms | pass |
| `python -m s09_agent_loop.official` | 3.12.15 | offline | 0 | 1197 ms | pass |
| `python -m s09_agent_loop.official` | 3.12.15 | offline | 0 | 2435 ms | pass |
| `python -m s09_agent_loop.official` | 3.12.15 | offline | 0 | 1012 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase03.py`: `test_schema_and_validation`, `test_error_results`, `test_wire_roundtrip`, `test_fake_multiple_tools`, `test_recovery_after_bad_args`, `test_preflight_prevents_actions`, `test_history_repeated_id`, `test_deepseek_two_turn_wire`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Duplicate tool call IDs, budget preflight, finish-reason protocol.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Bounded model-driven tool loop with protocol validation the honest answer names one concrete boundary the teaching implementation does not cover.
