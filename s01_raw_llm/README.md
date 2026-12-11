# S01 — Raw LLM Call

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> One request, one response.

## Problem and mechanism

Inspect the actual HTTP payload, headers, endpoint, finish reason and token usage before adding abstractions. The injected transport allows deterministic tests without network. HTTP errors and timeouts surface as ProviderError; no automatic retry yet.

## Implementation

[Read the core implementation](../mini_langchain/models/openai.py). [Upstream reference](https://api-docs.deepseek.com/api/create-chat-completion/).

From repository root:

```sh
python -m s01_raw_llm.code
python -m unittest discover -s tests -v
```

See [official.py](official.py) for the comparison boundary and [phase contract](../docs/architecture/phase-01.md) for limitations. The offline output is scripted or fixture data, not measured inference.

![Data flow](images/architecture.svg)
