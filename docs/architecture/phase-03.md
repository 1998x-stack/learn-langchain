# Phase 03 acceptance — tools and agent loop

## Contracts
- Typed synchronous Python functions (named str/int/float/bool parameters, optional defaults) become BaseTool with an inspect-derived JSON Schema. Required fields, unknown fields, strict types and duplicate names checked.
- ToolCall preserves raw arguments (including malformed JSON) and ID; AIMessage can have empty content with calls. ToolMessage status is local metadata, not a provider wire field.
- Binding is request-local, does not mutate the original model. OpenAI-compatible adapters send schemas and serialize assistant calls and matched results. DeepSeek explicitly disables thinking on tool requests, per [official tool calls](https://api-docs.deepseek.com/guides/tool_calls/). Thinking-mode reasoning replay is not implemented. Anthropic remains text-only and rejects tool binding.
- Registry returns sanitized error results for malformed JSON, unknown tool, invalid args, exceptions, oversized or nonserializable outputs. Reject duplicate JSON keys and nonfinite constants. Tool output is untrusted data, not permission.
- Agent validates prior call/result history and IDs, performs whole-batch budget preflight before execution, runs sequentially, and requires a normal finish reason. Model calls and tool calls are bounded. The last model round cannot launch more tools. Limit errors carry diagnostic incomplete history, not a resumable checkpoint.
- Fake scripts model output but local tools run. Injected transport fixtures exercise two actual protocol turns without network. No live inference claimed.

## Limits
Not a production sandbox. Only trusted, fast, read-only/pure local tools in demos; synchronous functions cannot be forcibly timed out or rolled back. Max result characters limits returned content, not execution cost or memory. No permissions, durable deduplication, parallel tools, retry, multimodal tools, nested JSON schemas, provider-native strict schema mode, streaming tool deltas, or Anthropic tool blocks. No claim of complete compatibility. AgentExecutor inherits Runnable but only sync loop is native; concurrent runs sharing scripted model responses are scheduling-dependent.

## Verify
Run cumulative unit and parity suites and all lesson demos. Test both normal and failure branches: malformed JSON, duplicate IDs, orphan results, unknown tools, validation errors, exception sanitization, truncated response, budgets, no mutation of base model and two-turn DeepSeek wire fixture. Live mode requires a real configured key and supported provider.
