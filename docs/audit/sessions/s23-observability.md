# S23 Observability — audit note

## 1. Learning goal
Metadata-only traces and bounded transport retry.

> Metadata-only spans, explicit parents across worker threads, reported token usage or null, monotonic duration and bounded selected-status transport retries. No whole-agent retry.

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s23_observability/code.py`: `experiment`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-08.md` and
`docs/architecture/phase-08.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s23_observability.code` | 3.11.18 | offline | 0 | 57 ms | pass |
| `python -m s23_observability.code` | 3.11.18 | offline | 0 | 58 ms | pass |
| `python -m s23_observability.code` | 3.11.18 | offline | 0 | 47 ms | pass |
| `python -m s23_observability.code` | 3.11.18 | offline | 0 | 45 ms | pass |
| `python -m s23_observability.code` | 3.12.15 | offline | 0 | 57 ms | pass |
| `python -m s23_observability.code` | 3.12.15 | offline | 0 | 49 ms | pass |
| `python -m s23_observability.code` | 3.12.15 | offline | 0 | 49 ms | pass |
| `python -m s23_observability.code` | 3.12.15 | offline | 0 | 74 ms | pass |
| `python -m s23_observability.code` | 3.12.15 | offline | 0 | 48 ms | pass |
| `python -m s23_observability.official` | 3.12.15 | offline | 0 | 2847 ms | pass |
| `python -m s23_observability.official` | 3.12.15 | offline | 0 | 970 ms | pass |
| `python -m s23_observability.official` | 3.12.15 | offline | 0 | 998 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase08.py`: `test_retry_bounded`, `test_trace_redaction_and_usage`, `test_approve_reject_integrated`, `test_report_rejects_fabricated_and_accepts_abstention`, `test_immutable_note_replay`, `test_same_query_is_not_parallel_research`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Span parent closure, redaction, no fabricated usage, export overwrite guard.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Metadata-only traces and bounded transport retry the honest answer names one concrete boundary the teaching implementation does not cover.
