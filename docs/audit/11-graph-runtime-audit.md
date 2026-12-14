# 11 — Graph runtime audit

## Verified behaviour (fixture / deterministic)

| Boundary | Probe | Result |
|---|---|---|
| Missing START edge | `compile()` | `GraphCompileError` |
| Unreachable node | `compile()` | `GraphCompileError` listing the node |
| Undeclared `Command.goto` | `advance()` | `InvalidUpdateError` before commit |
| Unknown state field in an update | `apply_writes` | `InvalidUpdateError('unknown state field')`, no state change |
| Two writers on a `LastValue` channel | `apply_writes` | `InvalidUpdateError`, atomic rejection |
| Router sees own writes only | sibling-write probe | confirmed (router input is `apply_writes(frame.state, [update])`) |
| Failed node | `advance()` | exception propagates, **no** commit, frame unchanged |
| Task budget | `Send` fan-out of 3 with `max_graph_tasks=2` | `GraphTaskLimitError` |
| Recursion limit | self-loop with `recursion_limit ∈ {1,2,3}` | `GraphRecursionError` |
| Incomplete join at end | fan-out with one branch to END | `GraphDeadlockError` |
| Advance with no pending tasks | direct call | `GraphDeadlockError` |
| Fan-out via conditional edges | list-returning router | 2 tasks in one superstep |
| Join over two sources | `add_edge(["left","right"], "join")` | fires once both arrive |
| External mutation of `frame.state` | direct `__setitem__` | **allowed** — see AUD-007 |

## Lists are not edges (AUD-003, fixed)

Before the fix:

```python
StateGraph(State).add_node("a", f).add_edge(START, ["a", "b"]).compile()
# TypeError: unhashable type: 'list'   <- escaped from compile()
```

After the fix: `GraphCompileError("edge target must be a single node name")`, and the same
guard covers join targets, join sources, edge sources and declared `destinations`.
Fan-out is expressed only through `add_conditional_edges` returning a list, which is what the
runtime actually implements.

## Superstep semantics observed

`benchmarks.graph_eval` (3 node fan-out + join, concurrency 1/2/4):

```
supersteps=3 task_count=5 final_total=29   (identical for max_concurrency 1, 2 and 4)
step 1 tasks=[dispatch]           state.numbers=[2,3,4]
step 2 tasks=[square, square, square]  state.squares=[4,9,16]
step 3 tasks=[sum]                state.total=29
```

The barrier is real: `squares` is only visible to `sum` after the merge, and the same result
is produced at any concurrency, so ordering does not leak into the result.

## Framework granularity difference (documented, not a defect)

| | Mini | LangGraph 1.3.2 |
|---|---|---|
| Barrier event | `StepEvent` per superstep (3) | not exposed |
| Task event | listed inside the barrier event (4 tasks) | `stream_mode="debug"` emits 4 `task` events |
| Final state | identical (`total = 29`) | identical |

Reporting "4 supersteps" for LangGraph would be wrong, and reporting "3 events" for mini as
"3 tasks" would also be wrong. Both numbers are reported with their definition.

## Known limitation (AUD-007, P3)

`RunFrame` is `@dataclass(frozen=True)` but `state: dict` is mutable:

```python
frame = graph.start({"xs": []})
frame.state["n"] = 99        # accepted
graph.advance(frame)         # sees 99
```

Node actions receive `deepcopy(...)`, so a *node* cannot corrupt the frame; only code that
already holds the frame can. Fixing it would mean a read-only mapping type in the public
checkpoint contract, so it is documented rather than changed in this audit.

## Not implemented (stated)

No async scheduler, no distributed lease, no cross-graph control flow, no pending-write
recovery, no `interrupt()` primitive inside the mini runtime (the approval barrier in
Phase 7 is built from a dedicated `review` node).
