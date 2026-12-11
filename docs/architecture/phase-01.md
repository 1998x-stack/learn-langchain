# Phase 01 acceptance contract

## Supported
- S01: raw OpenAI-compatible text request, explicit timeout, sanitized HTTP/transport errors, injected fixture.
- S02: immutable system/human/AI/tool text message objects, role conversion, optional token counts and finish reason; wire round-trip only for role/content/tool ID, not provider metadata.
- S03: string or message-sequence input, normalized AIMessage result, OpenAI-compatible and Anthropic text adapters, scripted fake, opt-in live CLI.
- Tests cover request payloads, endpoints, system prompt conversion, missing/invalid payloads, error sanitization, no fake network, and optional official message/model parity.

## Not supported yet
Tool use, multimodal content, thinking/reasoning blocks and reasoning replay, response IDs, streaming, retries, batch, native async, callbacks, cache, exact provider token accounting, and Runnable composition. Anthropic usage counts here exclude separate cache counters. Do not use this teaching code as a production SDK. Live calls require a configured supported model and real credentials. No live inference or benchmark is claimed by this commit.

## Verification
Run the offline unit suite and all three demos. Optional official parity uses a separately pinned package. CI results are the source of truth; absent CI is not a pass. Transitive dependencies are not locked yet because the core has no dependencies; parity lock is a future reproducibility task.
