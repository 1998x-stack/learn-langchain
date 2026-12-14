# S24 Integrated — audit note

## 1. Learning goal
Integrated research agent with gated note and report checks.

> Parallel lexical retrieval, scoped preference memory, persisted approval for immutable note writes, structured report and citation membership validation. Scripted decisions drive actual local retrieval, checkpoint and effects.

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s24_integrated/code.py`: `build`, `scripted_start`, `scripted_finish`, `experiment`, `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-08.md` and
`docs/architecture/phase-08.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s24_integrated.code` | 3.11.18 | offline | 0 | 120 ms | pass |
| `python -m s24_integrated.code` | 3.11.18 | offline | 0 | 138 ms | pass |
| `python -m s24_integrated.code` | 3.11.18 | offline | 0 | 100 ms | pass |
| `python -m s24_integrated.code` | 3.11.18 | offline | 0 | 97 ms | pass |
| `python -m s24_integrated.code` | 3.12.15 | offline | 0 | 109 ms | pass |
| `python -m s24_integrated.code` | 3.12.15 | offline | 0 | 104 ms | pass |
| `python -m s24_integrated.code` | 3.12.15 | offline | 0 | 105 ms | pass |
| `python -m s24_integrated.code` | 3.12.15 | offline | 0 | 178 ms | pass |
| `python -m s24_integrated.code` | 3.12.15 | offline | 0 | 111 ms | pass |
| `python -m s24_integrated.official` | 3.12.15 | offline | 0 | 1008 ms | pass |
| `python -m s24_integrated.official` | 3.12.15 | offline | 0 | 1007 ms | pass |
| `python -m s24_integrated.official` | 3.12.15 | offline | 0 | 1075 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase08.py`: `test_retry_bounded`, `test_trace_redaction_and_usage`, `test_approve_reject_integrated`, `test_report_rejects_fabricated_and_accepts_abstention`, `test_immutable_note_replay`, `test_same_query_is_not_parallel_research`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Parallel retrieval, gated note, report validation, checkpoint history.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Integrated research agent with gated note and report checks the honest answer names one concrete boundary the teaching implementation does not cover.
