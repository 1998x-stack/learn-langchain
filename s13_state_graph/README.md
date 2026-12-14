# S13 — StateGraph

[中文](README.zh.md) · [Roadmap](../ROADMAP.md)

> Separate construction from execution.

TypedDict declares state keys; add_node registers a callable or Runnable, add_edge wires control flow, compile validates references and captures an execution plan. Node outputs are partial state updates, not whole-state replacement.

![Mechanism](images/architecture.svg)

Run from root:

```sh
python -m s13_state_graph.code
python -m s13_state_graph.official # optional parity extra
```

[Core implementation](../mini_langchain/graph/) · [Pinned upstream source](https://github.com/langchain-ai/langgraph/blob/d2155000d4a94395e27d857937649e8c2ef5c6d9/libs/langgraph/langgraph/graph/state.py) · [Acceptance and differences](../docs/architecture/phase-05.md). All examples are deterministic local computations or scripted model responses.
