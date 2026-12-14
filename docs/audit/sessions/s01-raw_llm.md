# S01 Raw Llm — audit note

## 1. Learning goal
Raw HTTP chat completion wire protocol and error sanitization.

> Inspect the actual HTTP payload, headers, endpoint, finish reason and token usage before adding abstractions. The injected transport allows deterministic tests without network. HTTP errors and timeouts surface as ProviderError; no automatic

## 2. Core mechanism
The lesson is deliberately small: it imports only the cumulative `mini_langchain` surface it needs, prints what it actually computed, and asserts nothing that the test suite does not also check. Deterministic fixture data is used instead of a live provider unless `--live` is passed.

## 3. Files and call chain
Top-level functions in `s01_raw_llm/code.py`: `fixture_transport`, `main`.

Module the lesson exercises: `mini_langchain/` only. `official.py` is the only file allowed to
import LangChain/LangGraph, and `scripts/verify_curriculum.py` enforces that boundary.

## 4. Upstream mapping
See `docs/upstream_analysis/baseline.md` and
`docs/architecture/phase-01.md` for the accepted deviations of this lesson.

## 5. Actual execution
| `python -m s01_raw_llm.code` | 3.11.18 | offline | 0 | 70 ms | pass |
| `python -m s01_raw_llm.code` | 3.11.18 | offline | 0 | 63 ms | pass |
| `python -m s01_raw_llm.code` | 3.11.18 | offline | 0 | 63 ms | pass |
| `python -m s01_raw_llm.code` | 3.11.18 | offline | 0 | 58 ms | pass |
| `python -m s01_raw_llm.code` | 3.12.15 | offline | 0 | 136 ms | pass |
| `python -m s01_raw_llm.code` | 3.12.15 | offline | 0 | 67 ms | pass |
| `python -m s01_raw_llm.code` | 3.12.15 | offline | 0 | 56 ms | pass |
| `python -m s01_raw_llm.code` | 3.12.15 | offline | 0 | 62 ms | pass |
| `python -m s01_raw_llm.code` | 3.12.15 | offline | 0 | 61 ms | pass |

## 6. Test coverage
Explicit tests in `tests/test_phase01.py`: `test_wire_roundtrip`, `test_metadata_not_sent`, `test_bad_messages`, `test_fake_script_and_input`, `test_openai_compatible_wire`, `test_anthropic_wire`, `test_malformed_and_unsupported`, `test_http_error_sanitized`, `test_connection_error`.

Cross-cutting regressions from this audit: `tests/test_audit_regressions.py`.

## 7. Boundaries verified in this audit
Base URL joining, provider HTTP error sanitization, non-JSON and empty bodies.

## 8. Issues found and fixed
No defect was confirmed in this lesson during this audit. The verified scope is listed in section 7; nothing is claimed beyond it.

## 9. Current limitations
Teaching subset, not a drop-in replacement. No live inference is part of the offline demo: the default model answers are scripted.

## 10. Interview explanation
Explain the contract first (what the caller may pass and what is guaranteed back), then the failure modes you verify, then the measured evidence. For Raw HTTP chat completion wire protocol and error sanitization the honest answer names one concrete boundary the teaching implementation does not cover.
