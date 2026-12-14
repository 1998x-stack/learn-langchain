# S22 — Approval & Structured Output

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Pause before the effect, then resume with an explicit decision.

A committed review barrier persists raw call envelopes. Resume requires exact decision IDs and matching checkpoint version/run ID. The tool node verifies committed decisions before execution. JsonStrategy validates final JSON text; ToolStrategy validates a synthetic output tool call; ProviderStrategy sends a native JSON schema request through an explicitly opted-in OpenAI-compatible adapter and validates locally. No live enforcement claim.

![Mechanism](images/architecture.svg)

Run `python -m s22_interrupt.code`; official lower-level comparison: `python -m s22_interrupt.official` (parity extra). [Pinned source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents/middleware/human_in_the_loop.py) · [Acceptance](../docs/architecture/phase-07.md). No live inference.
