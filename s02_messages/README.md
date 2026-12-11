# S02 — Message Protocol

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Different wire formats, one vocabulary.

## Problem and mechanism

Raw role dictionaries couple the application to a provider. Introduce immutable text messages and explicit role conversion. Usage metadata is not part of outgoing wire serialization. ToolMessage preserves IDs but tool execution is deferred. Official message .type differs from wire role.

## Implementation

[Read the core implementation](../mini_langchain/core/messages.py). [Upstream reference](https://github.com/langchain-ai/langchain/tree/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/messages).

From repository root:

```sh
python -m s02_messages.code
python -m unittest discover -s tests -v
```

See [official.py](official.py) for the comparison boundary and [phase contract](../docs/architecture/phase-01.md) for limitations. The offline output is scripted or fixture data, not measured inference.

![Data flow](images/architecture.svg)
