# 18 — Engineering fixes

All changes are in commit `fix(runtime): correct retry, usage, edge validation, retrieval
abstention and abort recovery` unless stated otherwise.

| Issue | Files | Change | Regression test |
|---|---|---|---|
| AUD-001 | `models/transport.py`, `observability/retry.py` | `ProviderError(message, status, transient)`; transient classification for connection/timeout/OS failures and HTTP 408/425/429/500/502/503/504; `RetryTransport.retryable()` | `TransportTransientTests` (4) |
| AUD-002 | `core/messages.py`, `models/openai.py`, `models/anthropic.py` | new `parse_usage()` returns `Usage | None`; malformed metadata becomes unknown, not fatal and not zero | `UsageToleranceTests` (3) |
| AUD-003 | `graph/builder.py` | type validation for edge source/target, join source/target and declared destinations | `EdgeValidationTests` (5) |
| AUD-004 | `retrieval/retrievers.py`, `benchmarks/retrieval_eval.py`, `s12_retrieval/code.py`, `s24_integrated/code.py` | `lexical_tokens()` + `require_lexical_overlap` gate; benchmark reports both policies | `LexicalGateTests` (5) |
| AUD-005 | `persistence/sqlite.py`, `agents/harness.py` | `DurableGraph.replace_frame()`; `AgentHarness.abort()` with transcript repair and version/owner checks | `AbortRecoveryTests` (4) |
| AUD-006 | `models/config.py`, `.env.example` | verified `iagent` provider entry, `provider_settings()`, key-env fallback, native schema opt-in | `ProviderConfigTests` (3) |

## Design constraints honoured

- **No official framework inside `mini_langchain`.** `scripts/verify_curriculum.py` still
  reports `mini_runtime_dependencies = 0`, and the import-boundary assertion passes.
- **No silent contract rewrite.** `require_lexical_overlap` defaults to `False`; only the two
  lessons where abstention is a stated goal enable it. `abort()` is additive. `parse_usage`
  changes a fatal error into "unknown", which is strictly less destructive.
- **No weakened assertions.** The three pre-existing tests that touch changed code
  (`test_retry_bounded`, `test_eval_contract`, `test_partial_usage...`) still assert the same
  properties; the new tests add coverage rather than replacing it.
- **Fail closed.** Every new path refuses rather than guesses: unknown provider, empty key,
  stale version, foreign owner, pending frame on `replace_frame`.

## Boundaries deliberately not changed

| Considered | Decision |
|---|---|
| Make `RunFrame.state` read-only | Rejected for this audit: public checkpoint contract change (AUD-007 documented). |
| Add provider streaming to `raw_completion` | Rejected: verified as supported but out of scope; documented as a limitation. |
| Move report validation into the research graph | Rejected: would restructure a lesson contract; the semantics are documented and tested. |
| Raise `min_score` instead of adding a gate | Rejected: measured to trade recall for abstention. |
| Add `langchain-openai` as a live dependency | Rejected: a thin `BaseChatModel` over the shared transport keeps the wire payload identical and adds no dependency. |

## Commit sequence

```
test(examples): add full curriculum execution runner
feat(provider): support the verified iagent standard gateway
fix(runtime): correct retry, usage, edge validation, retrieval abstention and abort recovery
docs(audit): record the evidence trail, issue registry and 24 session notes
chore(ci): run the example runner, failure injection and release gate
chore(release): finalize engineering acceptance
```
