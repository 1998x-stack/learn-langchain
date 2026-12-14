# S16 Pregel — audit note

## 1. Learning goal
Bulk-synchronous plan/execute/update supersteps.

> Schedule the next superstep, execute ready nodes on independent copies of the same committed snapshot, then merge writes at a barrier. A list-source join waits for all sources; Send retains independent tasks. RunFrame exposes committed stat

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s16_pregel/code.py`: `build`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-06.md` and
`docs/architecture/phase-06.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s16_pregel.code` | 3.11.18 | offline | 0 | 53 ms | pass |
| `python -m s16_pregel.code` | 3.11.18 | offline | 0 | 55 ms | pass |
| `python -m s16_pregel.code` | 3.11.18 | offline | 0 | 41 ms | pass |
| `python -m s16_pregel.code` | 3.11.18 | offline | 0 | 41 ms | pass |
| `python -m s16_pregel.code` | 3.12.15 | offline | 0 | 51 ms | pass |
| `python -m s16_pregel.code` | 3.12.15 | offline | 0 | 50 ms | pass |
| `python -m s16_pregel.code` | 3.12.15 | offline | 0 | 69 ms | pass |
| `python -m s16_pregel.code` | 3.12.15 | offline | 0 | 89 ms | pass |
| `python -m s16_pregel.code` | 3.12.15 | offline | 0 | 53 ms | pass |
| `python -m s16_pregel.official` | 3.12.15 | offline | 0 | 1101 ms | pass |
| `python -m s16_pregel.official` | 3.12.15 | offline | 0 | 1876 ms | pass |
| `python -m s16_pregel.official` | 3.12.15 | offline | 0 | 1053 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase06.py`: `test_codec_full_message_roundtrip`, `test_restart_history_and_isolation`, `test_stale_and_revision`, `test_concurrent_advance_only_one_execution`, `test_failed_step_and_encoding_rollback`, `test_real_process_crash_and_effect_dedup`, `test_turn_trim_preserves_tool_pairs`, `test_thread_chat_reopen_and_trim`, `test_store_version_prefix_delete_reopen`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Superstep barrier, task limits, recursion limit, incomplete join.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Bulk-synchronous plan/execute/update supersteps the honest answer names one concrete boundary the teaching implementation does not cover.
