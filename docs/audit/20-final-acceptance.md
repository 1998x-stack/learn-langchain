# 20 — Final acceptance

## A. Repository status

| Item | Value |
|---|---|
| Baseline commit | `40a937a2e5d0694a166ca3f43e55a1c6aee784cb` |
| Working branch | `audit/live-experiment-framework-evaluation` |
| Audit run id | `audit-40a937a-20261214T101246Z` |
| Audit head commit | `56ffc716d55285e35aadef92f513985627684a23` |
| Pull request | [#9](https://github.com/1998x-stack/learn-langchain/pull/9) — `MERGEABLE`, `CLEAN` |
| Merge commit | `cb44566d97f40201035eb1b6e6e4c7d46154f7dd` (normal merge commit, no force push) |
| PR CI | run `49265560482` — `offline (3.11)`, `offline (3.12)`, `parity` all **success** |
| Merge CI on `main` | run `49265869736` — **success** |
| Phase branches | all eight preserved on `origin` after the merge |
| Merge policy | normal merge commit, no force push, no branch deletion |

## B. Functional gates

| Gate | Status | Evidence |
|---|---|---|
| 24 lesson offline examples | PASS | 24/24 exit 0 ([05](05-examples-execution-report.md)) |
| Applicable official demos | PASS | 23/23 exit 0, 1 documented not-applicable |
| Cumulative offline tests | PASS | 114 ran / 94 executed / 20 skipped (3.11); 114/114 (3.12) |
| Official parity tests | PASS | 20/20 |
| P0 issues fixed and verified | PASS | none open |
| P1 issues fixed and verified | PASS | AUD-001, AUD-004, AUD-005 |
| Regression test per confirmed bug | PASS | 24 new tests |
| Unauthorized tool side effects | PASS | 0 in every probe ([14](14-security-audit.md)) |
| Thread isolation | PASS | 6-thread probe + `test_restart_history_and_isolation` |
| Recovery without known state corruption | PASS | 7 crash boundaries, 0 duplicate effects |
| Integrated agent end to end | PASS | fixture (approve/reject) and live (3 model calls) |

## C. Live experiment gates

| Gate | Status | Evidence |
|---|---|---|
| Provider configuration verified | PASS | `GET /v1/models` lists `iagent/standard` |
| Real model smoke tests | PARTIAL | 15/16 pass; 1 unreproduced intermittent error ([08](08-live-inference-results.md)) |
| Paired comparison within shared capability | PASS | 8 tasks × 2 frameworks, 33 model calls ([09](09-framework-comparison.md)) |
| Every live result has evidence | PASS | per-run JSONL with usage, latency, call counts |
| Fixture and live clearly separated | PASS | `mode` field on every record; separate documents |
| Unsupported capability / blocker recorded | PASS | `seed` = PARTIALLY_SUPPORTED; streaming unused; budget cap |
| API key absent from all artifacts | PASS | `scripts/verify_release.py` secret scan + manual diff review |

## D. Documentation gates

| Gate | Status |
|---|---|
| 24 session audit notes | PASS (`docs/audit/sessions/`, generated from recorded runs) |
| Issue registry complete | PASS (`issues.md`, `issues.json`) |
| Framework comparison with real data | PASS |
| Results traceable to a commit | PASS — every report carries `commit_sha` |
| Commands verified | PASS — every command in [19](19-reproducibility-guide.md) was executed |
| README consistent with behaviour | PASS — updated for the provider, the gate and the audit entry points |
| Documentation index | PASS — `docs/audit/README.md` |
| Remaining risks listed | PASS — sections E and F |

## E. Remaining limitations (honest)

1. **Live smoke.** One `Agentic RAG` run raised an unreproduced `AttributeError`. It is an open
   P2 observation with a documented diagnostic path, not a fixed defect.
2. **Paired evaluation is n = 1 per task** after correcting the experiment configuration. Two
   repetitions were executed under the earlier configuration and are reported, but they are not
   the authoritative numbers.
3. **No Linux execution in this audit.** CI covers Linux/Python 3.12; this host is macOS arm64.
4. **Retrieval is lexical.** No semantic embeddings; Chinese tokenization is weak by
   construction; citation membership does not prove entailment.
5. **Provider `seed` is not honoured**, so live answers are not reproducible.
6. **Streaming is verified but unused** by the adapter; streamed usage was not captured.
7. **Durability limits.** One serialized writer per checkpoint database; the write lock spans a
   whole superstep; no distributed lease; no remote exactly-once.
8. **`RunFrame.state` is externally mutable** (AUD-007, P3).
9. **Report validation in S24 runs after the graph completes**, so an approved note can persist
   even when the report is later rejected. Documented and tested, not restructured.
10. **No authenticated tenancy.** `user_id` is a trusted caller claim.
11. **No license chosen.** Repository owner must select one before redistribution.

## F. Merge evidence

| Check before merge | Result |
|---|---|
| `origin/main` had not moved since the baseline | `40a937a` at merge time |
| PR mergeability | `MERGEABLE` / `CLEAN`, no conflicts |
| Required CI on the PR head | all three jobs success |
| P0 / P1 open at merge time | 0 / 0 |
| Credential scan of the PR diff | no match for `sk-…`, `ghp_…`, `AKIA…`, PEM keys or inline key assignments |
| Files changed | 85 files, +6 817 / −85 |
| Post-merge `origin/main` | `cb44566`, CI run `49265869736` success |
| Phase branches after merge | `phase-01` … `phase-08` all still present |

## G. Final verdict

**PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS**

Justification: every offline gate is green; three P1 defects were found, root-caused, fixed and
covered by regression tests; the live provider was verified capability by capability and
exercised end to end; the paired comparison was executed with real inference and its limits are
stated. The open items are environment gaps (Linux, live repetition count), documented
teaching-scope limitations, and one unreproduced intermittent failure that is reported as open
rather than closed.
