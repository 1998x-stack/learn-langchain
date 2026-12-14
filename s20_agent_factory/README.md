# S20 — Agent Factory

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Compile one agent harness from reusable primitives.

create_agent builds a graph with lifecycle nodes, model/tool routing and durable state. RuntimeContext carries trusted user scope, explicit attributes and optional namespaced store. Full history persists; optional context budget trims only model input.

![Mechanism](images/architecture.svg)

Run `python -m s20_agent_factory.code`; official lower-level comparison: `python -m s20_agent_factory.official` (parity extra). [Pinned source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents/factory.py) · [Acceptance](../docs/architecture/phase-07.md). No live inference.
