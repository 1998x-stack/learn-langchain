# S10 — Documents & Splitting

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Preserve provenance before indexing.

Document contains text, metadata and ID. TextLoader reads an explicit UTF-8 path. Character windows preserve exact start/end offsets and overlap; whitespace-only chunks omitted. This is not a token-aware or recursive splitter.

![Mechanism](images/architecture.svg)

Run from root:
```sh
python -m s10_documents.code
python -m s10_documents.official # optional parity extra
```

[Source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/documents/base.py) · [Acceptance](../docs/architecture/phase-04.md). All retrieval calculations are local and deterministic.
