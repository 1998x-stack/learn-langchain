# 07 — Provider capability matrix (live)

Artifact: `experiments/framework_evaluation/reports/capability-matrix.json`
Probe: `python scripts/discover_provider_capabilities.py`
Endpoint: `https://iagent.iauto.com/v1` · Model requested: `iagent/standard`
Credential: read from the environment only; never printed, logged or written to the artifact.

## Model list

`GET /v1/models` → HTTP 200, `application/json`, 37 ms. Four IDs:

```
bge-m3-b300/bge-m3
deepseek.v.4-b300/DeepSeek-V4-Flash
qwen3.5-b300/Qwen3.5-122B
iagent/standard
```

`iagent/standard` is present, so the configured model ID is real.
`GET /models` on the host root (without `/v1`) returns HTTP 200 with `text/html` — the SPA
fallback. That is why the mini transport must fail closed on non-JSON 200 bodies, and why
the base URL must include `/v1`.

## Matrix (17 capabilities, 14 HTTP requests)

| Capability | Verdict | Evidence |
|---|---|---|
| basic_completion | SUPPORTED | 200, body `PONG` |
| finish_reason | SUPPORTED | `stop` / `tool_calls` present |
| usage_reporting | SUPPORTED | `usage.prompt_tokens` / `completion_tokens` present |
| gateway_model_routing | DOCUMENTED_DIFFERENCE | requested `iagent/standard`, response `model` = `DeepSeek-V4-Flash` |
| system_message | SUPPORTED | instruction obeyed |
| multi_turn | SUPPORTED | assistant history respected |
| tool_call_single | SUPPORTED | 1 structured call, `finish_reason = tool_calls` |
| tool_result_continuation | SUPPORTED | `role: tool` message consumed, answer `5` |
| tool_calls_multiple | SUPPORTED | `add` + `mul` in one turn |
| streaming_sse | SUPPORTED | `text/event-stream`, 15 `data:` chunks, `[DONE]` sentinel |
| json_object_mode | SUPPORTED | `{"ok": true}` |
| native_json_schema | SUPPORTED | strict schema honoured, `{ "total": 5 }` |
| temperature | SUPPORTED | `temperature: 0` accepted |
| seed | PARTIALLY_SUPPORTED | accepted, but two identical calls with `seed=7` produced different text |
| error_shape | SUPPORTED | unknown model → HTTP 400 with a JSON `error` object |
| reasoning_fields | SUPPORTED | message carries `reasoning` (chain of thought) alongside `content` |
| embeddings_endpoint | SUPPORTED | `POST /embeddings` with `bge-m3-b300/bge-m3` → 1024 dimensions |

## Protocol notes that changed the adapter design

1. **Non-standard envelope fields.** Responses carry `ec_transfer_params`,
   `kv_transfer_params`, `prompt_text`, `prompt_logprobs`, `prompt_token_ids`,
   `routed_experts`, `stop_reason`, `weight_versions` at the top level plus `audio`,
   `function_call`, `reasoning`, `refusal` inside `message`. The adapter ignores unknown
   keys instead of rejecting the response.
2. **`reasoning` is not `reasoning_content`.** Tool-result continuation worked without
   replaying `reasoning`, so the adapter does not send it back. Not sending chain of
   thought is also the safer default.
3. **Streaming exists but is not used by the adapter.** `raw_completion` pins
   `stream: false`; the streaming capability is recorded as verified-and-unused.
4. **`include_usage` in a stream was ignored** (`usage_in_stream: false`). A streaming
   adapter would therefore report unknown usage, not zero.
5. **A 200 with `text/html` is a valid response on this host.** The transport rejects it as
   `provider returned invalid JSON`, which is the correct fail-closed behaviour.

## What this matrix does not prove

It is a single point-in-time probe of one endpoint from one machine. It says nothing about
rate limits, availability, cost, or numerical reproducibility (`seed` already fails). It is
also not a claim that arbitrary OpenAI-compatible providers behave the same way.
