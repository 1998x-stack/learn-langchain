# S12 Retrieval — audit note

## 1. Learning goal
Fixed and agentic RAG with citation-membership checking.

> BaseRetriever inherits Runnable. Fixed RAG uses LCEL to retrieve once; agentic RAG exposes a search tool and lets the model decide when to retrieve. Results retain only evidence actually retrieved/returned to the model. Citation validation 

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s12_retrieval/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-04.md` and
`docs/architecture/phase-04.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s12_retrieval.code` | 3.11.18 | offline | 0 | 148 ms | pass |
| `python -m s12_retrieval.code` | 3.11.18 | offline | 0 | 74 ms | pass |
| `python -m s12_retrieval.code` | 3.11.18 | offline | 0 | 56 ms | pass |
| `python -m s12_retrieval.code` | 3.11.18 | offline | 0 | 57 ms | pass |
| `python -m s12_retrieval.code` | 3.12.15 | offline | 0 | 72 ms | pass |
| `python -m s12_retrieval.code` | 3.12.15 | offline | 0 | 59 ms | pass |
| `python -m s12_retrieval.code` | 3.12.15 | offline | 0 | 59 ms | pass |
| `python -m s12_retrieval.code` | 3.12.15 | offline | 0 | 64 ms | pass |
| `python -m s12_retrieval.code` | 3.12.15 | offline | 0 | 59 ms | pass |
| `python -m s12_retrieval.official` | 3.12.15 | offline | 0 | 1653 ms | pass |
| `python -m s12_retrieval.official` | 3.12.15 | offline | 0 | 1903 ms | pass |
| `python -m s12_retrieval.official` | 3.12.15 | offline | 0 | 1196 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase04.py`: `test_offsets_and_overlap`, `test_embedding_stability`, `test_ranking_filter_and_isolation`, `test_atomic_bad_embedding`, `test_fixed_and_agentic`, `test_eval_contract`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Fabricated citations, no-evidence abstention, retrieval call accounting.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Fixed and agentic RAG with citation-membership checking the honest answer names one concrete boundary the teaching implementation does not cover.
