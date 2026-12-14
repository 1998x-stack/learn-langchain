# S02 Messages — audit note

## 1. Learning goal
Message roles, tool envelopes and lossless wire conversion.

> Raw role dictionaries couple the application to a provider. Introduce immutable text messages and explicit role conversion. Usage metadata is not part of outgoing wire serialization. ToolMessage preserves IDs but tool execution is deferred.

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s02_messages/code.py`: `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/baseline.md` and
`docs/architecture/phase-01.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s02_messages.code` | 3.11.18 | offline | 0 | 27 ms | pass |
| `python -m s02_messages.code` | 3.11.18 | offline | 0 | 29 ms | pass |
| `python -m s02_messages.code` | 3.11.18 | offline | 0 | 23 ms | pass |
| `python -m s02_messages.code` | 3.11.18 | offline | 0 | 24 ms | pass |
| `python -m s02_messages.code` | 3.12.15 | offline | 0 | 36 ms | pass |
| `python -m s02_messages.code` | 3.12.15 | offline | 0 | 30 ms | pass |
| `python -m s02_messages.code` | 3.12.15 | offline | 0 | 27 ms | pass |
| `python -m s02_messages.code` | 3.12.15 | offline | 0 | 29 ms | pass |
| `python -m s02_messages.code` | 3.12.15 | offline | 0 | 29 ms | pass |
| `python -m s02_messages.official` | 3.12.15 | offline | 0 | 194 ms | pass |
| `python -m s02_messages.official` | 3.12.15 | offline | 0 | 115 ms | pass |
| `python -m s02_messages.official` | 3.12.15 | offline | 0 | 131 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase01.py`: `test_wire_roundtrip`, `test_metadata_not_sent`, `test_bad_messages`, `test_fake_script_and_input`, `test_openai_compatible_wire`, `test_anthropic_wire`, `test_malformed_and_unsupported`, `test_http_error_sanitized`, `test_connection_error`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Role/type round-trip, tool envelope preservation, `content=None` with tool calls.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Message roles, tool envelopes and lossless wire conversion the honest answer names one concrete boundary the teaching implementation does not cover.
