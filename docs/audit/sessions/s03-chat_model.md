# S03 Chat Model — audit note

## 1. Learning goal
BaseChatModel invoke contract over provider adapters.

> BaseChatModel normalizes input and delegates generation. OpenAI-compatible providers share one adapter; Anthropic uses a separate leading system prompt and content blocks. FakeChatModel consumes scripted responses, never calls the network. 

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s03_chat_model/code.py`: `application`, `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/baseline.md` and
`docs/architecture/phase-01.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s03_chat_model.code` | 3.11.18 | offline | 0 | 74 ms | pass |
| `python -m s03_chat_model.code` | 3.11.18 | offline | 0 | 63 ms | pass |
| `python -m s03_chat_model.code` | 3.11.18 | offline | 0 | 51 ms | pass |
| `python -m s03_chat_model.code` | 3.11.18 | offline | 0 | 53 ms | pass |
| `python -m s03_chat_model.code` | 3.12.15 | offline | 0 | 65 ms | pass |
| `python -m s03_chat_model.code` | 3.12.15 | offline | 0 | 64 ms | pass |
| `python -m s03_chat_model.code` | 3.12.15 | offline | 0 | 57 ms | pass |
| `python -m s03_chat_model.code` | 3.12.15 | offline | 0 | 57 ms | pass |
| `python -m s03_chat_model.code` | 3.12.15 | offline | 0 | 59 ms | pass |
| `python -m s03_chat_model.official` | 3.12.15 | offline | 0 | 1736 ms | pass |
| `python -m s03_chat_model.official` | 3.12.15 | offline | 0 | 1007 ms | pass |
| `python -m s03_chat_model.official` | 3.12.15 | offline | 0 | 1037 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase01.py`: `test_wire_roundtrip`, `test_metadata_not_sent`, `test_bad_messages`, `test_fake_script_and_input`, `test_openai_compatible_wire`, `test_anthropic_wire`, `test_malformed_and_unsupported`, `test_http_error_sanitized`, `test_connection_error`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Provider normalization, timeout and key validation, unsupported payload rejection.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For BaseChatModel invoke contract over provider adapters the honest answer names one concrete boundary the teaching implementation does not cover.
