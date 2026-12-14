# S21 — Middleware

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Compose behavior without changing the loop.

Before hooks run in registration order; after hooks reverse it. First wrap is outermost, with single-use continuation. ModelRouter and SkillRouter select model and registered tool subset. Hidden tools are denied even if emitted by the model.

![Mechanism](images/architecture.svg)

Run `python -m s21_middleware.code`; official lower-level comparison: `python -m s21_middleware.official` (parity extra). [Pinned source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/langchain_v1/langchain/agents/middleware/types.py) · [Acceptance](../docs/architecture/phase-07.md). No live inference.
