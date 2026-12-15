# CE-005 — Continuation cardinality and lifetime

Run `python counterexamples/continuation_misuse/run.py`.

| Comparison | Expected observed outcome |
|---|---|
| Hypothetical V05 tool extension: compose(twice, effect) | actual local counter becomes 2 |
| V06 tool wrapper twice | counter becomes 1; ContinuationError; no answer |
| V05 model handler retained then called after run | request count increases 1 to 2 |
| V06 retained model handler | request count stays 1; ContinuationError |
| V06 retained tool handler | counter remains 1; ContinuationError |

The first comparison is explicitly a proposed extension, not an existing V05 tool path. The late V05 model continuation is an actual V05 implementation behavior. Counts come from real local function calls. One-call permission is consumed before the effect, so a post-effect exception cannot enable retry. This is process-local, not exactly-once or rollback.
