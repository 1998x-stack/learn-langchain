# S23 — Observability & Retry

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Trace execution without storing prompts.

Metadata-only spans, explicit parents across worker threads, reported token usage or null, monotonic duration and bounded selected-status transport retries. No whole-agent retry.

![Mechanism](images/architecture.svg)

Run `python -m s23_observability.code` and optional `python -m s23_observability.official`. [Pinned source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/callbacks/manager.py) · [Acceptance](../docs/architecture/phase-08.md).
