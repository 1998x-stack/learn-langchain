# S14 Reducers — audit note

## 1. Learning goal
Channel reducers, LastValue conflict and message identity.

> Default LastValue accepts one write per key per step. Annotated fields use a binary reducer. Multiple writes are merged in stable scheduling order. add_messages replaces explicit matching message IDs, appends new or ID-less messages; messag

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s14_reducers/code.py`: `build`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-05.md` and
`docs/architecture/phase-05.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s14_reducers.code` | 3.11.18 | offline | 0 | 62 ms | pass |
| `python -m s14_reducers.code` | 3.11.18 | offline | 0 | 50 ms | pass |
| `python -m s14_reducers.code` | 3.11.18 | offline | 0 | 41 ms | pass |
| `python -m s14_reducers.code` | 3.11.18 | offline | 0 | 41 ms | pass |
| `python -m s14_reducers.code` | 3.12.15 | offline | 0 | 53 ms | pass |
| `python -m s14_reducers.code` | 3.12.15 | offline | 0 | 45 ms | pass |
| `python -m s14_reducers.code` | 3.12.15 | offline | 0 | 54 ms | pass |
| `python -m s14_reducers.code` | 3.12.15 | offline | 0 | 47 ms | pass |
| `python -m s14_reducers.code` | 3.12.15 | offline | 0 | 51 ms | pass |
| `python -m s14_reducers.official` | 3.12.15 | offline | 0 | 1250 ms | pass |
| `python -m s14_reducers.official` | 3.12.15 | offline | 0 | 1487 ms | pass |
| `python -m s14_reducers.official` | 3.12.15 | offline | 0 | 1175 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase05.py`: `test_linear_and_compiled_snapshot`, `test_compile_validation`, `test_reducers_message_ids`, `test_conflict_atomicity`, `test_snapshot_parallel_barrier`, `test_join_uneven_paths`, `test_router_sees_own_update_only`, `test_command_and_send_limits`, `test_invalid_updates_and_routes`, `test_failed_node_no_state_commit`, `test_incomplete_join`, `test_agent_parity_and_budget`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Multiple writers on LastValue, reducer purity, message identity by `id`.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Channel reducers, LastValue conflict and message identity the honest answer names one concrete boundary the teaching implementation does not cover.
