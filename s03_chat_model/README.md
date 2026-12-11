# S03 — ChatModel

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Swap the provider, not the application.

## Problem and mechanism

BaseChatModel normalizes input and delegates generation. OpenAI-compatible providers share one adapter; Anthropic uses a separate leading system prompt and content blocks. FakeChatModel consumes scripted responses, never calls the network. Text-only; multimodal, streaming, thinking blocks, tool binding, callbacks and runnable integration are deliberately deferred.

## Implementation

[Read the core implementation](../mini_langchain/models/base.py). [Upstream reference](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/language_models/chat_models.py).

From repository root:

```sh
python -m s03_chat_model.code
python -m unittest discover -s tests -v
```

See [official.py](official.py) for the comparison boundary and [phase contract](../docs/architecture/phase-01.md) for limitations. The offline output is scripted or fixture data, not measured inference.

![Data flow](images/architecture.svg)
