# S20 Agent Factory — audit note

## 1. Learning goal
create_agent graph factory with lifecycle middleware.

> create_agent builds a graph with lifecycle nodes, model/tool routing and durable state. RuntimeContext carries trusted user scope, explicit attributes and optional namespaced store. Full history persists; optional context budget trims only 

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s20_agent_factory/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-07.md` and
`docs/architecture/phase-07.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s20_agent_factory.code` | 3.11.18 | offline | 0 | 72 ms | pass |
| `python -m s20_agent_factory.code` | 3.11.18 | offline | 0 | 73 ms | pass |
| `python -m s20_agent_factory.code` | 3.11.18 | offline | 0 | 65 ms | pass |
| `python -m s20_agent_factory.code` | 3.11.18 | offline | 0 | 64 ms | pass |
| `python -m s20_agent_factory.code` | 3.12.15 | offline | 0 | 97 ms | pass |
| `python -m s20_agent_factory.code` | 3.12.15 | offline | 0 | 66 ms | pass |
| `python -m s20_agent_factory.code` | 3.12.15 | offline | 0 | 69 ms | pass |
| `python -m s20_agent_factory.code` | 3.12.15 | offline | 0 | 289 ms | pass |
| `python -m s20_agent_factory.code` | 3.12.15 | offline | 0 | 65 ms | pass |
| `python -m s20_agent_factory.official` | 3.12.15 | offline | 0 | 1315 ms | pass |
| `python -m s20_agent_factory.official` | 3.12.15 | offline | 0 | 1256 ms | pass |
| `python -m s20_agent_factory.official` | 3.12.15 | offline | 0 | 1266 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase07.py`: `test_factory_and_middleware_order`, `test_hidden_tool_cannot_execute`, `test_model_route`, `test_wrapper_cannot_call_twice_or_substitute`, `test_structured`, `test_durable_review_decisions`, `test_approval_both_outcomes`, `test_memory_and_history`, `test_provider_wire_and_dynamic_empty_tools`, `test_non_native_empty_tool_history`, `test_committed_review_recovery_and_mixed_batch`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Lifecycle order, hidden tool requests, wrapper continuation single-use.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For create_agent graph factory with lifecycle middleware the honest answer names one concrete boundary the teaching implementation does not cover.
