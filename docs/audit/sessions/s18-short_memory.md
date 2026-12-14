# S18 Short Memory — audit note

## 1. Learning goal
Thread transcript vs trimmed model context.

> ThreadChat persists complete conversation history in checkpointed state. Trim a contiguous suffix of user-started turns with leading system messages retained; tool-call/result groups cannot be split. A pluggable budget estimator is not a pr

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s18_short_memory/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-06.md` and
`docs/architecture/phase-06.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s18_short_memory.code` | 3.11.18 | offline | 0 | 68 ms | pass |
| `python -m s18_short_memory.code` | 3.11.18 | offline | 0 | 66 ms | pass |
| `python -m s18_short_memory.code` | 3.11.18 | offline | 0 | 63 ms | pass |
| `python -m s18_short_memory.code` | 3.11.18 | offline | 0 | 61 ms | pass |
| `python -m s18_short_memory.code` | 3.12.15 | offline | 0 | 80 ms | pass |
| `python -m s18_short_memory.code` | 3.12.15 | offline | 0 | 64 ms | pass |
| `python -m s18_short_memory.code` | 3.12.15 | offline | 0 | 64 ms | pass |
| `python -m s18_short_memory.code` | 3.12.15 | offline | 0 | 93 ms | pass |
| `python -m s18_short_memory.code` | 3.12.15 | offline | 0 | 64 ms | pass |
| `python -m s18_short_memory.official` | 3.12.15 | offline | 0 | 318 ms | pass |
| `python -m s18_short_memory.official` | 3.12.15 | offline | 0 | 248 ms | pass |
| `python -m s18_short_memory.official` | 3.12.15 | offline | 0 | 242 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase06.py`: `test_codec_full_message_roundtrip`, `test_restart_history_and_isolation`, `test_stale_and_revision`, `test_concurrent_advance_only_one_execution`, `test_failed_step_and_encoding_rollback`, `test_real_process_crash_and_effect_dedup`, `test_turn_trim_preserves_tool_pairs`, `test_thread_chat_reopen_and_trim`, `test_store_version_prefix_delete_reopen`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Tool call/result pairs cannot be split by trimming; budget errors.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Thread transcript vs trimmed model context the honest answer names one concrete boundary the teaching implementation does not cover.
