# S12 — Retriever & RAG

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Retrieve evidence, then answer.

BaseRetriever inherits Runnable. Fixed RAG uses LCEL to retrieve once; agentic RAG exposes a search tool and lets the model decide when to retrieve. Results retain only evidence actually retrieved/returned to the model. Citation validation checks ID membership, not factual entailment.

![Mechanism](images/architecture.svg)

Run from root:
```sh
python -m s12_retrieval.code
python -m s12_retrieval.official # optional parity extra
```

[Source](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/retrievers.py) · [Acceptance](../docs/architecture/phase-04.md). Run python -m benchmarks.retrieval_eval for actual ranking metrics; --live opts in to model inference only. Default answers are scripted.
