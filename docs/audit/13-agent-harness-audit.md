# 13 — Agent harness audit

## Lifecycle and ordering (fixture)

| Check | Result |
|---|---|
| `before_agent` runs in registration order | confirmed |
| `after_agent` and `after_model` run in reverse order | confirmed |
| `wrap_model_call` / `wrap_tool_call` compose outer-first | confirmed by a nested-middleware test |
| Continuation can be called at most once per wrapper | `RuntimeError("middleware continuation already used")` |
| Continuation may be *not* called (short-circuit) | allowed, and it cannot widen privileges |
| `before_agent` / `after_agent` are observational | they receive a `deepcopy` of state; nothing they do can change the run |
| Model replacement via `ModelRouter` | allowed and tested |
| Tool narrowing via `SkillRouter` | allowed; expanding is rejected |
| `model_calls` counts model-node turns, including a middleware short-circuit | documented and tested |

## Privilege checks that actually fail closed

| Attempt | Observed |
|---|---|
| Hidden tool call (filtered out by `SkillRouter`) | `ToolMessage {"error": "tool_not_visible"}`, no execution |
| Unregistered tool name from the model | `{"error": "tool_not_visible"}`, no execution |
| Middleware calls `request.override(tools=...+("write_note",))` | `AgentProtocolError("middleware selected unregistered tools")` |
| Wrapper narrows then re-expands the tool set | `AgentProtocolError("wrapper expanded selected tools")` |
| Wrapper substitutes an already-approved tool call | `ApprovalError("tool middleware cannot substitute approved calls")` |
| Wrapper returns an uncorrelated `ToolMessage` | `AgentProtocolError("tool wrapper must return correlated ToolMessage")` |
| Model emits duplicate tool call IDs | `AgentProtocolError("duplicate tool call ID")` |
| Model ends a tool turn with a non-tool finish reason | `AgentProtocolError("incomplete model response")` |
| Model returns no output tool under `ToolStrategy` | `StructuredOutputError("missing output tool call")` |
| Model returns the output tool plus another call | `StructuredOutputError("output tool must be the only call")` |

## Context budget honesty

The budget is applied to the history **before** the response-format system message and before
middleware overrides. It is therefore not a hard cap on the final request. This was already
documented in `docs/architecture/phase-07.md` and is re-confirmed here; no change was made,
because making it a hard cap would silently drop middleware-injected context.
`trim_history` also refuses to split a tool call/result pair and raises `ContextBudgetError`
when system + newest turn does not fit.

## Structured output

| Strategy | Mechanism | Live verified |
|---|---|---|
| `JsonStrategy` | final message must be complete JSON matching scalar fields | yes (tool strategy / JSON text) |
| `ToolStrategy` | one synthetic `submit_structured_response` call | yes |
| `ProviderStrategy` | explicit `response_format: json_schema` on an opted-in model | yes — produced `{total: 5}` from the gateway |

A validation failure fails the step; there is no repair or retry, by design.

## Harness benchmark (fixture, real SQLite)

`python -m benchmarks.harness_eval` →

| Decision | Pause | Version | Reopened | Effects before approval | Effects after resume | Receipts | Final | Model calls | Tool calls |
|---|---|---|---|---|---|---|---|---|---|
| approve | interrupted | 2 | interrupted | 0 | 7 | 1 | completed | 2 | 1 |
| reject | interrupted | 2 | interrupted | 0 | 0 | 0 | completed | 2 | 1 |

The `tool_calls` counter counts *requested* calls, including the rejected one; effects are
counted separately. That distinction is what makes the rejection row meaningful.

## Failure injected: bricked thread (AUD-005, fixed)

```
turn1: completed, version 3
turn2: RuntimeError (permanent provider configuration failure)
checkpoint: version 5, pending (Task(node='model'),)
new turn:   CheckpointConflict: unfinished agent run; use resume
resume:     RuntimeError again -> thread permanently unusable
```

After the fix, `abort()` commits v6 with `pending == ()` and the next turn completes. The
regression test also asserts that aborting a paused approval executes nothing and leaves a
valid transcript.

## Not implemented (stated)

Per-call parallel review, editing approved arguments, a general `interrupt()`/`Command(resume)`
API, authenticated multi-tenancy (the user id is a trusted caller argument), and any sandbox
for middleware — middleware is trusted Python.
