# Phase 02 — Runnable & LCEL acceptance

## Contracts
S04: Runnable invoke, callable coercion, explicit config propagation. BaseChatModel now inherits Runnable. S05: flattened sequences, reverse pipe coercion, prompt construction, strict JSON/text parsers. S06: ordered parallel fan-out, first-match branch, passthrough. S07: ordered batch/abatch, optional exception collection, native async lambda/generator, bounded local concurrency, lazy synchronous transforms and async transforms.

## Key design boundaries
- Config is an explicit argument, not the upstream ContextVar model. Bound and call configs merge tags and shallow metadata/configurable maps; call scalar keys win. Nested mutable values and shared branch input must not be mutated. No tracing callbacks, schema introspection, configurable-field routing, retries, serialization or graph introspection.
- Default pool bound 4; max_concurrency caps each local pool/semaphore, not the total number of nested tasks. Input order preserved, scheduling order not guaranteed. FakeChatModel script consumption is protected by a lock but concurrent response-to-input mapping is scheduling-dependent.
- Sync failure propagates after pool cleanup; async failure cancels sibling awaitables, but an executing worker thread or external side effect cannot be forcibly cancelled. No provider-level bulk API.
- A normal runnable buffers upstream and emits a single full output; generator and passthrough/text parser can preserve chunks. Additive chunks are required when buffering multiple values. Empty buffered stream raises ValueError. Parallel and branch stream produce one full value. Sync-only generator in async mode buffers and emits one collected result; native async transform required for incremental async. Models still return one complete AIMessage (no SSE).
- Prompt outputs plain strings or message lists, not upstream PromptValue. Templates are trusted Python format strings; JSON parser accepts complete strict JSON only (no repair/partial parsing). No claim of full upstream parity.
- All demos and CI are offline; no live provider streaming or timing benchmark claimed.

## Verification
Run python -m unittest discover -s tests -v plus all seven lesson demos. Optional pinned langchain-core parity checks overlapping behaviors only. S01–S03 tests remain mandatory.
