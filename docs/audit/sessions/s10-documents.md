# S10 Documents — audit note

## 1. Learning goal
Documents, provenance offsets and character splitters.

> Document contains text, metadata and ID. TextLoader reads an explicit UTF-8 path. Character windows preserve exact start/end offsets and overlap; whitespace-only chunks omitted. This is not a token-aware or recursive splitter.

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s10_documents/code.py`: `load_corpus`, `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-04.md` and
`docs/architecture/phase-04.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s10_documents.code` | 3.11.18 | offline | 0 | 82 ms | pass |
| `python -m s10_documents.code` | 3.11.18 | offline | 0 | 28 ms | pass |
| `python -m s10_documents.code` | 3.11.18 | offline | 0 | 24 ms | pass |
| `python -m s10_documents.code` | 3.11.18 | offline | 0 | 49 ms | pass |
| `python -m s10_documents.code` | 3.12.15 | offline | 0 | 28 ms | pass |
| `python -m s10_documents.code` | 3.12.15 | offline | 0 | 29 ms | pass |
| `python -m s10_documents.code` | 3.12.15 | offline | 0 | 31 ms | pass |
| `python -m s10_documents.code` | 3.12.15 | offline | 0 | 24 ms | pass |
| `python -m s10_documents.code` | 3.12.15 | offline | 0 | 26 ms | pass |
| `python -m s10_documents.official` | 3.12.15 | offline | 0 | 81 ms | pass |
| `python -m s10_documents.official` | 3.12.15 | offline | 0 | 80 ms | pass |
| `python -m s10_documents.official` | 3.12.15 | offline | 0 | 81 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase04.py`: `test_offsets_and_overlap`, `test_embedding_stability`, `test_ranking_filter_and_isolation`, `test_atomic_bad_embedding`, `test_fixed_and_agentic`, `test_eval_contract`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Unicode offsets, empty and whitespace-only chunks, duplicate source IDs.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Documents, provenance offsets and character splitters the honest answer names one concrete boundary the teaching implementation does not cover.
