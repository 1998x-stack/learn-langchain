# S13 State Graph — audit note

## 1. Learning goal
StateGraph construction, compile validation and channels.

> TypedDict declares state keys; add_node registers a callable or Runnable, add_edge wires control flow, compile validates references and captures an execution plan. Node outputs are partial state updates, not whole-state replacement.

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s13_state_graph/code.py`: `build`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/phase-05.md` and
`docs/architecture/phase-05.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s13_state_graph.code` | 3.11.18 | offline | 0 | 60 ms | pass |
| `python -m s13_state_graph.code` | 3.11.18 | offline | 0 | 57 ms | pass |
| `python -m s13_state_graph.code` | 3.11.18 | offline | 0 | 42 ms | pass |
| `python -m s13_state_graph.code` | 3.11.18 | offline | 0 | 41 ms | pass |
| `python -m s13_state_graph.code` | 3.12.15 | offline | 0 | 55 ms | pass |
| `python -m s13_state_graph.code` | 3.12.15 | offline | 0 | 45 ms | pass |
| `python -m s13_state_graph.code` | 3.12.15 | offline | 0 | 49 ms | pass |
| `python -m s13_state_graph.code` | 3.12.15 | offline | 0 | 49 ms | pass |
| `python -m s13_state_graph.code` | 3.12.15 | offline | 0 | 53 ms | pass |
| `python -m s13_state_graph.official` | 3.12.15 | offline | 0 | 1099 ms | pass |
| `python -m s13_state_graph.official` | 3.12.15 | offline | 0 | 1131 ms | pass |
| `python -m s13_state_graph.official` | 3.12.15 | offline | 0 | 1086 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase05.py`: `test_linear_and_compiled_snapshot`, `test_compile_validation`, `test_reducers_message_ids`, `test_conflict_atomicity`, `test_snapshot_parallel_barrier`, `test_join_uneven_paths`, `test_router_sees_own_update_only`, `test_command_and_send_limits`, `test_invalid_updates_and_routes`, `test_failed_node_no_state_commit`, `test_incomplete_join`, `test_agent_parity_and_budget`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Missing START edge, unreachable nodes, undeclared destinations.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For StateGraph construction, compile validation and channels the honest answer names one concrete boundary the teaching implementation does not cover.
