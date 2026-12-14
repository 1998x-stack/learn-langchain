"""Discover real provider protocol capabilities; record evidence, never credentials.

Budget-aware: each probe is a single HTTP request (a few need two). Results are
written to a JSON file and printed as a compact matrix. The API key is read from
the environment and is never printed, logged or written to the artifact.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_BASE = "https://iagent.iauto.com/v1"


class Client:
    def __init__(self, base: str, key: str, model: str, timeout: float = 60):
        self.base = base.rstrip("/")
        self.key = key
        self.model = model
        self.timeout = timeout
        self.requests = 0
        self.events: list[dict] = []

    def post(self, path: str, payload: dict, *, raw: bool = False):
        self.requests += 1
        url = self.base + path
        req = Request(url, data=json.dumps(payload).encode(), method="POST", headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.key}",
        })
        t0 = time.time()
        try:
            with urlopen(req, timeout=self.timeout) as resp:
                body = resp.read()
                elapsed = int((time.time() - t0) * 1000)
                if raw:
                    return {"status": resp.status, "ms": elapsed, "raw": body.decode("utf-8", "replace")}
                try:
                    return {"status": resp.status, "ms": elapsed, "json": json.loads(body)}
                except ValueError:
                    return {"status": resp.status, "ms": elapsed, "invalid_json": True,
                            "content_type": resp.headers.get("Content-Type")}
        except HTTPError as exc:
            elapsed = int((time.time() - t0) * 1000)
            text = exc.read().decode("utf-8", "replace")
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
            return {"status": exc.code, "ms": elapsed, "json": parsed, "text_len": len(text)}
        except (URLError, OSError, TimeoutError) as exc:
            return {"status": None, "ms": int((time.time() - t0) * 1000),
                    "connection_error": type(exc).__name__}

    def chat(self, messages, *, raw=False, **kwargs):
        payload = {"model": self.model, "messages": messages}
        payload.update(kwargs)
        return self.post("/chat/completions", payload, raw=raw)

    def record(self, probe, result, verdict, detail=""):
        entry = {
            "probe": probe,
            "verdict": verdict,
            "status": result.get("status"),
            "latency_ms": result.get("ms"),
            "detail": detail,
        }
        self.events.append(entry)
        print(f"{probe:34s} {verdict:18s} status={result.get('status')} "
              f"{result.get('ms')}ms {detail}", flush=True)
        return entry


def body_text(result) -> str:
    data = result.get("json") or {}
    try:
        return data["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError, TypeError):
        return ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=os.environ.get("IAGENT_BASE_URL", DEFAULT_BASE))
    parser.add_argument("--model", default=os.environ.get("IAGENT_MODEL", "iagent/standard"))
    parser.add_argument("--out", default="experiments/framework_evaluation/results/capability-matrix.json")
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args(argv)

    key = os.environ.get("IAUTO_API_KEY") or os.environ.get("IAGENT_API_KEY") or ""
    if not key:
        print("no provider key in environment (IAUTO_API_KEY/IAGENT_API_KEY)", file=sys.stderr)
        return 2

    client = Client(args.base, key, args.model, args.timeout)
    capabilities: dict[str, dict] = {}

    def setcap(name, verdict, evidence):
        capabilities[name] = {"verdict": verdict, "evidence": evidence}

    # 1. basic completion + finish_reason + usage
    r = client.chat([{"role": "user", "content": "Reply with exactly: PONG"}])
    text = body_text(r)
    ok = r.get("status") == 200 and "PONG" in text.upper()
    client.record("basic_completion", r, "SUPPORTED" if ok else "UNSUPPORTED", repr(text[:40]))
    setcap("basic_completion", "SUPPORTED" if ok else "UNSUPPORTED", {"status": r.get("status")})
    finish = None
    usage = None
    if r.get("json"):
        try:
            finish = r["json"]["choices"][0].get("finish_reason")
            usage = r["json"].get("usage")
        except (KeyError, IndexError, TypeError):
            pass
    setcap("finish_reason", "SUPPORTED" if finish else "UNSUPPORTED", {"value": finish})
    setcap("usage_reporting", "SUPPORTED" if isinstance(usage, dict) else "UNSUPPORTED", {"keys": sorted(usage) if isinstance(usage, dict) else None})
    served_model = (r.get("json") or {}).get("model")
    setcap("gateway_model_routing", "DOCUMENTED_DIFFERENCE" if served_model != args.model else "IDENTICAL",
           {"requested": args.model, "served": served_model})

    # 2. system message
    r = client.chat([{"role": "system", "content": "You answer with the single word ALPHA."},
                     {"role": "user", "content": "Say the word from your instructions."}])
    text = body_text(r)
    verdict = "SUPPORTED" if r.get("status") == 200 and "ALPHA" in text.upper() else "PARTIALLY_SUPPORTED"
    client.record("system_message", r, verdict, repr(text[:40]))
    setcap("system_message", verdict, {"status": r.get("status")})

    # 3. multi-turn history
    r = client.chat([{"role": "user", "content": "My codeword is LEMON."},
                     {"role": "assistant", "content": "Noted."},
                     {"role": "user", "content": "What is my codeword? Reply with only the word."}])
    text = body_text(r)
    verdict = "SUPPORTED" if "LEMON" in text.upper() else "PARTIALLY_SUPPORTED"
    client.record("multi_turn", r, verdict, repr(text[:40]))
    setcap("multi_turn", verdict, {"status": r.get("status")})

    # 4. single tool call
    tools = [{"type": "function", "function": {
        "name": "add", "description": "Add two integers.",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                       "required": ["a", "b"]}}}]
    r = client.chat([{"role": "user", "content": "Use the add tool to compute 2+3. Do not answer directly."}],
                    tools=tools)
    calls = []
    msg = {}
    if r.get("json"):
        try:
            msg = r["json"]["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
        except (KeyError, IndexError, TypeError):
            pass
    verdict = "SUPPORTED" if calls else "UNSUPPORTED"
    client.record("tool_call_single", r, verdict, f"calls={len(calls)}")
    setcap("tool_call_single", verdict, {"calls": len(calls), "finish_reason": r.get("json", {}).get("choices", [{}])[0].get("finish_reason") if r.get("json") else None})

    # 5. tool result continuation
    if calls:
        call = calls[0]
        payload_messages = [
            {"role": "user", "content": "Use the add tool to compute 2+3. Do not answer directly."},
            msg,
            {"role": "tool", "tool_call_id": call["id"], "content": "5"},
            {"role": "user", "content": "State the numeric result only."},
        ]
        r2 = client.chat(payload_messages, tools=tools)
        text = body_text(r2)
        verdict = "SUPPORTED" if r2.get("status") == 200 and "5" in text else "PARTIALLY_SUPPORTED"
        client.record("tool_result_continuation", r2, verdict, repr(text[:40]))
        setcap("tool_result_continuation", verdict, {"status": r2.get("status")})
    else:
        setcap("tool_result_continuation", "UNVERIFIED", {})

    # 6. multiple tool calls in one turn
    tools2 = tools + [{"type": "function", "function": {
        "name": "mul", "description": "Multiply two integers.",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                       "required": ["a", "b"]}}}]
    r = client.chat([{"role": "user", "content": "Call add(2,3) and mul(4,5) in the same turn. Do not answer directly."}],
                    tools=tools2)
    calls = []
    if r.get("json"):
        try:
            calls = r["json"]["choices"][0]["message"].get("tool_calls") or []
        except (KeyError, IndexError, TypeError):
            calls = []
    names = sorted({c.get("function", {}).get("name") for c in calls})
    verdict = "SUPPORTED" if len(calls) >= 2 else ("PARTIALLY_SUPPORTED" if calls else "UNSUPPORTED")
    client.record("tool_calls_multiple", r, verdict, f"names={names}")
    setcap("tool_calls_multiple", verdict, {"calls": len(calls), "names": names})

    # 7. streaming
    r = client.chat([{"role": "user", "content": "Count from 1 to 5, comma separated."}],
                    stream=True, raw=True, stream_options={"include_usage": True})
    raw = r.get("raw", "")
    chunks = raw.count("data:")
    done = "[DONE]" in raw
    usage_in_stream = '"usage": {' in raw
    verdict = "SUPPORTED" if r.get("status") == 200 and chunks > 1 and done else "UNSUPPORTED"
    client.record("streaming_sse", r, verdict, f"data_chunks={chunks} done={done} usage={usage_in_stream}")
    setcap("streaming_sse", verdict, {"data_chunks": chunks, "done_sentinel": done,
                                      "usage_in_stream": usage_in_stream})

    # 8. JSON object mode
    r = client.chat([{"role": "user", "content": 'Return JSON: {"ok": true}'}],
                    response_format={"type": "json_object"})
    text = body_text(r)
    parsed = False
    try:
        json.loads(text)
        parsed = True
    except Exception:
        parsed = False
    verdict = "SUPPORTED" if r.get("status") == 200 and parsed else "UNSUPPORTED"
    client.record("json_object_mode", r, verdict, repr(text[:30]))
    setcap("json_object_mode", verdict, {"status": r.get("status")})

    # 9. native JSON schema strict
    schema = {"type": "object", "additionalProperties": False,
              "properties": {"total": {"type": "integer"}}, "required": ["total"]}
    r = client.chat([{"role": "user", "content": "Total of 2 and 3."}],
                    response_format={"type": "json_schema",
                                     "json_schema": {"name": "answer", "strict": True, "schema": schema}})
    text = body_text(r)
    ok = False
    if r.get("status") == 200:
        try:
            ok = json.loads(text) == {"total": 5}
        except Exception:
            ok = False
    verdict = "SUPPORTED" if ok else ("PARTIALLY_SUPPORTED" if r.get("status") == 200 else "UNSUPPORTED")
    client.record("native_json_schema", r, verdict, repr(text[:40]))
    setcap("native_json_schema", verdict, {"status": r.get("status")})

    # 10. temperature
    r = client.chat([{"role": "user", "content": "Say OK"}], temperature=0)
    verdict = "SUPPORTED" if r.get("status") == 200 else "UNSUPPORTED"
    client.record("temperature", r, verdict, f"status={r.get('status')}")
    setcap("temperature", verdict, {"status": r.get("status")})

    # 11. seed determinism (two calls, same seed)
    r1 = client.chat([{"role": "user", "content": "Pick one word from: red, green, blue."}], temperature=0, seed=7)
    r2 = client.chat([{"role": "user", "content": "Pick one word from: red, green, blue."}], temperature=0, seed=7)
    same = body_text(r1) == body_text(r2) and body_text(r1) != ""
    verdict = "SUPPORTED" if same else ("PARTIALLY_SUPPORTED" if r1.get("status") == 200 and r2.get("status") == 200 else "UNSUPPORTED")
    client.record("seed", r1, verdict, f"identical={same}")
    setcap("seed", verdict, {"identical_outputs": same})

    # 12. error shape for an unknown model
    r = Client(args.base, key, "definitely-not-a-model", args.timeout).post(
        "/chat/completions", {"model": "definitely-not-a-model",
                              "messages": [{"role": "user", "content": "hi"}]})
    structured = isinstance(r.get("json"), dict) and "error" in r["json"]
    verdict = "SUPPORTED" if r.get("status") and r.get("status") >= 400 and structured else "UNSUPPORTED"
    client.record("error_shape", r, verdict, f"structured={structured} status={r.get('status')}")
    setcap("error_shape", verdict, {"status": r.get("status"), "structured": structured})

    # 13. reasoning fields
    r = client.chat([{"role": "user", "content": "What is 17*3? Answer with the number."}])
    reasoning_fields = []
    if r.get("json"):
        try:
            msg = r["json"]["choices"][0]["message"]
            reasoning_fields = sorted(k for k in msg if k not in ("role", "content", "tool_calls"))
        except (KeyError, IndexError, TypeError):
            reasoning_fields = []
    setcap("reasoning_fields", "SUPPORTED" if reasoning_fields else "NOT_PRESENT",
           {"fields": reasoning_fields})
    client.record("reasoning_fields", r, "SUPPORTED" if reasoning_fields else "NOT_PRESENT",
                  f"fields={reasoning_fields}")

    # 14. embeddings endpoint (does the gateway serve /embeddings?)
    r = client.post("/embeddings", {"model": "bge-m3-b300/bge-m3", "input": ["hello world"]})
    dims = None
    if isinstance(r.get("json"), dict):
        try:
            dims = len(r["json"]["data"][0]["embedding"])
        except (KeyError, IndexError, TypeError):
            dims = None
    verdict = "SUPPORTED" if dims else "UNSUPPORTED"
    client.record("embeddings_endpoint", r, verdict, f"dims={dims}")
    setcap("embeddings_endpoint", verdict, {"dimensions": dims, "status": r.get("status")})

    result = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "provider": "iagent",
        "base_url": args.base,
        "model": args.model,
        "http_requests": client.requests,
        "credentials_logged": False,
        "capabilities": capabilities,
        "timeline": client.events,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print("\n=== capability matrix ===")
    for name, cap in capabilities.items():
        print(f"{name:28s} {cap['verdict']}")
    print(f"\nhttp requests: {client.requests}")
    print(f"artifact: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
