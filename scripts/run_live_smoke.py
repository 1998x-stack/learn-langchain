"""Opt-in live smoke tests: every item performs real provider inference.

Requires an explicitly configured provider (default LLM_PROVIDER=iagent with a
verified OpenAI-compatible endpoint). Nothing here runs in CI: it is skipped
unless --live is given and a key is present.

Rules enforced by this runner:
* keys are read from the environment only and never written to artifacts;
* every item has an explicit timeout, model-call bound and tool bound;
* provider errors are recorded as sanitized categories, never raw payloads;
* token usage is recorded as reported by the provider or left null.
"""
from __future__ import annotations

import argparse
import json
import traceback
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import TypedDict, Annotated
import operator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mini_langchain.core.messages import AIMessage, HumanMessage, SystemMessage, ToolCall  # noqa: E402
from mini_langchain.core.parsers import StrOutputParser  # noqa: E402
from mini_langchain.core.prompts import ChatPromptTemplate, PromptTemplate  # noqa: E402
from mini_langchain.core.runnable import RunnableLambda, RunnableParallel  # noqa: E402
from mini_langchain.core.tools import tool  # noqa: E402
from mini_langchain.agents.loop import AgentExecutor  # noqa: E402
from mini_langchain.agents.graph_agent import GraphAgent  # noqa: E402
from mini_langchain.agents import create_agent  # noqa: E402
from mini_langchain.agents.structured import JsonStrategy, ToolStrategy, ProviderStrategy  # noqa: E402
from mini_langchain.graph import StateGraph, START, END  # noqa: E402
from mini_langchain.models.config import live_model, provider_settings  # noqa: E402
from mini_langchain.models.openai import OpenAIChatModel, raw_completion  # noqa: E402
from mini_langchain.models.transport import ProviderError, post_json  # noqa: E402
from mini_langchain.observability import TraceRecorder  # noqa: E402
from mini_langchain.persistence import SQLiteSaver, SQLiteStore  # noqa: E402
from mini_langchain.persistence.short_memory import ThreadChat  # noqa: E402
from mini_langchain.research import ResearchAgent  # noqa: E402
from mini_langchain.retrieval.rag import fixed_rag, agentic_rag  # noqa: E402

KEY_ENVS = ("IAGENT_API_KEY", "IAUTO_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY")


class MeteredModel(OpenAIChatModel):
    """Counts and times every HTTP completion request; records reported usage."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls: list[dict] = []
        self._lock = Lock()

    def _request(self, messages, schemas, *, response_format=None):
        started = time.perf_counter()
        try:
            reply = super()._request(messages, schemas, response_format=response_format)
        except ProviderError as exc:
            with self._lock:
                self.calls.append({
                    "ms": int((time.perf_counter() - started) * 1000),
                    "status": exc.status,
                    "error": "provider_error",
                    "tools": len(schemas or ()),
                    "input_tokens": None,
                    "output_tokens": None,
                })
            raise
        with self._lock:
            self.calls.append({
                "ms": int((time.perf_counter() - started) * 1000),
                "status": 200,
                "error": None,
                "tools": len(schemas or ()),
                "input_tokens": None if reply.usage is None else reply.usage.input_tokens,
                "output_tokens": None if reply.usage is None else reply.usage.output_tokens,
                "finish_reason": reply.finish_reason,
                "tool_calls": len(reply.tool_calls),
            })
        return reply

    def metered_post_json(self):
        """A raw transport that records the same evidence as _request."""
        def transport(url, headers, payload, timeout):
            started = time.perf_counter()
            try:
                result = self.transport(url, headers, payload, timeout)
            except ProviderError as exc:
                with self._lock:
                    self.calls.append({"ms": int((time.perf_counter() - started) * 1000),
                                       "status": exc.status, "error": "provider_error",
                                       "input_tokens": None, "output_tokens": None})
                raise
            from mini_langchain.core.messages import parse_usage
            usage = parse_usage(result.get("usage"),input_key="prompt_tokens",output_key="completion_tokens")
            choice = (result.get("choices") or [{}])[0] if result.get("choices") else {}
            with self._lock:
                self.calls.append({
                    "ms": int((time.perf_counter() - started) * 1000),
                    "status": 200,
                    "error": None,
                    "input_tokens": usage.input_tokens if usage is not None else None,
                    "output_tokens": usage.output_tokens if usage is not None else None,
                    "finish_reason": choice.get("finish_reason"),
                })
            return result
        return transport

    def reset(self):
        with self._lock:
            self.calls.clear()

    def totals(self):
        with self._lock:
            calls = list(self.calls)
        known = [c for c in calls if c["input_tokens"] is not None and c["output_tokens"] is not None]
        return {
            "model_calls": len(calls),
            "input_tokens": sum(c["input_tokens"] for c in known) if known and len(known)==len(calls) else None,
            "output_tokens": sum(c["output_tokens"] for c in known) if known and len(known)==len(calls) else None,
            "usage_reported_calls": len(known),
            "latency_ms": sum(c["ms"] for c in calls),
        }


def meter(model=None):
    if isinstance(model, MeteredModel):
        return model
    settings = provider_settings()
    if settings["adapter"] is not OpenAIChatModel:
        raise RuntimeError("live smoke runner supports OpenAI-compatible providers only")
    key = ""
    for name in settings["api_key_env"]:
        if name and os.getenv(name):
            key = os.environ[name]
            break
    return MeteredModel(api_key=key, model=settings["model"], base_url=settings["base_url"],
                        timeout=float(os.getenv("REQUEST_TIMEOUT", "60")),
                        native_json_schema=True)


@tool
def add(a: int, b: int) -> int:
    """Add two integers and return the sum."""
    return a + b


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers and return the product."""
    return a * b


TOOLS = {t.name: t for t in (add, multiply)}


def build_local_corpus_store():
    from s11_vectorstore.code import build_store
    return build_store()


class Corpus(TypedDict):
    question: str
    docs: Annotated[list, operator.add]


def item_raw_http(model):
    payload_messages = [{"role": "user", "content": "Reply with exactly: RAW_OK"}]
    result = raw_completion(api_key=model.api_key, base_url=model.base_url, model=model.model,
                            messages=payload_messages, timeout=model.timeout,
                            transport=model.metered_post_json())
    text = result["choices"][0]["message"].get("content") or ""
    usage = result.get("usage") or {}
    return {"answer": text, "ok": "RAW_OK" in text,
            "reported_prompt_tokens": usage.get("prompt_tokens"),
            "reported_completion_tokens": usage.get("completion_tokens")}


def item_base_chat_model(model):
    reply = model.invoke("Reply with exactly: MODEL_OK")
    return {"answer": reply.content, "ok": "MODEL_OK" in reply.content,
            "finish_reason": reply.finish_reason}


def item_multi_turn(model):
    messages = [SystemMessage("You answer with a single word."),
                HumanMessage("My codeword is LEMON."),
                AIMessage("Noted."),
                HumanMessage("What is my codeword? Answer with the word only.")]
    reply = model.invoke(messages)
    return {"answer": reply.content, "ok": "LEMON" in reply.content.upper()}


def item_runnable_sequence(model):
    chain = PromptTemplate("Reply with exactly: SEQ_{n}") | model | StrOutputParser()
    out = chain.invoke({"n": "OK"})
    return {"answer": out, "ok": "SEQ_OK" in out}


def item_runnable_parallel(model):
    chain = RunnableParallel({
        "first": PromptTemplate("Reply with exactly: ONE") | model | StrOutputParser(),
        "second": PromptTemplate("Reply with exactly: TWO") | model | StrOutputParser(),
    })
    out = chain.invoke({}, {"max_concurrency": 2})
    return {"answer": out, "ok": "ONE" in out["first"] and "TWO" in out["second"]}


def item_tool_call_single(model):
    agent = AgentExecutor(model, [add], max_steps=4, max_tool_calls=2)
    result = agent.invoke("Use the add tool to compute 2 + 3. Then state the number only.")
    return {"answer": result.answer, "ok": "5" in result.answer,
            "model_calls": result.model_calls, "tool_calls": result.tool_calls}


def item_tool_calls_multiple(model):
    agent = AgentExecutor(model, [add, multiply], max_steps=4, max_tool_calls=4)
    result = agent.invoke("Call add(2, 3) and multiply(4, 5) in one turn, then report both numbers.")
    text = result.answer
    return {"answer": text, "ok": "5" in text and "20" in text,
            "model_calls": result.model_calls, "tool_calls": result.tool_calls}


def item_agent_loop(model):
    agent = AgentExecutor(model, [add, multiply], max_steps=6, max_tool_calls=4)
    result = agent.invoke("Compute (2 + 3) * 4 by calling tools step by step, then state the final number only.")
    return {"answer": result.answer, "ok": "20" in result.answer,
            "model_calls": result.model_calls, "tool_calls": result.tool_calls}


def item_fixed_rag(model):
    retriever = build_local_corpus_store().as_retriever(k=3, min_score=0.01,
                                                        require_lexical_overlap=True)
    chain = fixed_rag(retriever, model)
    result = chain.invoke("Which similarity metric ranks vector store chunks?")
    return {"answer": result.answer, "citations_valid": result.citations_valid,
            "citations": list(result.citations), "evidence_ids": [d["id"] for d in result.evidence],
            "ok": result.citations_valid and bool(result.citations),
            "model_calls": result.model_calls}


def item_agentic_rag(model):
    retriever = build_local_corpus_store().as_retriever(k=3, min_score=0.01,
                                                        require_lexical_overlap=True)
    chain = agentic_rag(retriever, model, max_steps=4, max_tool_calls=3)
    result = chain.invoke("Which similarity metric ranks vector store chunks?")
    return {"answer": result.answer, "citations_valid": result.citations_valid,
            "citations": list(result.citations), "retrieval_calls": result.retrieval_calls,
            "ok": result.citations_valid and bool(result.citations),
            "model_calls": result.model_calls, "tool_calls": result.tool_calls}


def item_graph_agent(model):
    agent = GraphAgent(model, [add], max_steps=4, max_tool_calls=2)
    result = agent.invoke("Use the add tool to compute 7 + 8, then state the number only.")
    return {"answer": result.answer, "ok": "15" in result.answer,
            "model_calls": result.model_calls, "tool_calls": result.tool_calls}


def item_thread_memory(model):
    with TemporaryDirectory() as root:
        saver = SQLiteSaver(Path(root) / "thread.sqlite")
        chat = ThreadChat(model, saver, budget=4096)
        first = chat.invoke("t", "My codeword is ORCHID. Reply with OK only.")
        second = chat.invoke("t", "What is my codeword? Reply with the word only.")
        stored = saver.get("t").frame.state["messages"]
        return {"first": first.content, "answer": second.content,
                "ok": "ORCHID" in second.content.upper(),
                "persisted_messages": len(stored)}


def item_harness_structured(model):
    with TemporaryDirectory() as root:
        path = Path(root) / "harness.sqlite"
        saver = SQLiteSaver(path)
        agent = create_agent(model, [add], checkpointer=saver, approval_tools=["add"],
                             response_format=JsonStrategy({"total": int}), max_steps=5)
        run = agent.invoke("Use the add tool to compute 2 + 3, then answer with the total.",
                           thread_id="h", user_id="live")
        decisions = {}
        if run.status == "interrupted":
            decisions = {call["id"]: "approve" for call in run.approval_requests}
            run = agent.resume("h", user_id="live", expected_version=run.version,
                               run_id=run.run_id, decisions=decisions)
        return {"status": run.status, "structured_response": run.structured_response,
                "approved_calls": len(decisions),
                "ok": run.status == "completed" and run.structured_response == {"total": 5},
                "model_calls": run.model_calls, "tool_calls": run.tool_calls}


def item_tool_strategy(model):
    with TemporaryDirectory() as root:
        agent = create_agent(model, [add], checkpointer=SQLiteSaver(Path(root) / "ts.sqlite"),
                             response_format=ToolStrategy({"total": int}), max_steps=5)
        run = agent.invoke("Use the add tool to compute 4 + 5 and finish through the output tool.",
                           thread_id="ts", user_id="live")
        return {"status": run.status, "structured_response": run.structured_response,
                "ok": run.status == "completed" and run.structured_response is not None,
                "model_calls": run.model_calls, "tool_calls": run.tool_calls}


def item_provider_strategy(model):
    if not getattr(model, "native_json_schema", False):
        return {"ok": False, "skipped": True, "reason": "native json schema not explicitly enabled"}
    with TemporaryDirectory() as root:
        agent = create_agent(model, [add], checkpointer=SQLiteSaver(Path(root) / "ps.sqlite"),
                             response_format=ProviderStrategy({"total": int}), max_steps=3)
        run = agent.invoke("The total of 6 and 7. Return the configured JSON schema only.",
                           thread_id="ps", user_id="live")
        return {"status": run.status, "structured_response": run.structured_response,
                "ok": run.status == "completed" and run.structured_response == {"total": 13},
                "model_calls": run.model_calls}


def item_integrated_research(model, decision="approve"):
    with TemporaryDirectory() as root:
        root = Path(root)
        recorder = TraceRecorder("live")
        agent = ResearchAgent(model, build_local_corpus_store().as_retriever(k=3, min_score=0.01,
                                                                     require_lexical_overlap=True),
                              saver=SQLiteSaver(root / "cp.sqlite"),
                              store=SQLiteStore(root / "mem.sqlite"),
                              user_id="live", recorder=recorder)
        question = ("Which similarity metric ranks vector store chunks? "
                    "Save a short research note, then answer with a chunk citation.")
        run, report = agent.invoke(question, thread_id="research")
        approved = 0
        while run.status == "interrupted":
            decisions = {call["id"]: decision for call in run.approval_requests}
            approved += len(decisions)
            run, report = agent.resume("research", expected_version=run.version,
                                       run_id=run.run_id, decisions=decisions)
        notes = agent.store.search(("live", "research_notes"))
        return {"status": run.status, "answer": None if report is None else report.answer,
                "citations": None if report is None else list(report.citations),
                "approved_calls": approved, "notes_stored": len(notes),
                "ok": report is not None and report.status == "answered" and bool(report.citations),
                "model_calls": run.model_calls, "tool_calls": run.tool_calls,
                "trace": recorder.summary()}


ITEMS = [
    ("raw_http", item_raw_http),
    ("base_chat_model", item_base_chat_model),
    ("multi_turn", item_multi_turn),
    ("runnable_sequence", item_runnable_sequence),
    ("runnable_parallel", item_runnable_parallel),
    ("tool_call_single", item_tool_call_single),
    ("tool_calls_multiple", item_tool_calls_multiple),
    ("agent_loop", item_agent_loop),
    ("fixed_rag", item_fixed_rag),
    ("agentic_rag", item_agentic_rag),
    ("graph_agent", item_graph_agent),
    ("thread_memory", item_thread_memory),
    ("agent_harness_structured", item_harness_structured),
    ("structured_tool_strategy", item_tool_strategy),
    ("structured_provider_strategy", item_provider_strategy),
    ("integrated_research_approve", lambda m: item_integrated_research(m, "approve")),
]


def _safe_detail(exc: BaseException) -> dict:
    """Deepest frame plus the message. Framework errors are already sanitized."""
    frames = traceback.extract_tb(exc.__traceback__)
    where = None
    if frames:
        last = frames[-1]
        where = f"{Path(last.filename).name}:{last.lineno}:{last.name}"
    return {"where": where, "type": type(exc).__name__}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="required: perform real inference")
    parser.add_argument("--only", default="", help="comma separated item names")
    parser.add_argument("--out", default="experiments/framework_evaluation/results/live-smoke.jsonl")
    parser.add_argument("--timeout", type=int, default=60, help="per HTTP request timeout")
    parser.add_argument("--max-model-calls",type=int,default=60)
    args = parser.parse_args(argv)
    if not args.live:
        print("refusing to run without --live (this runner makes real provider calls)", file=sys.stderr)
        return 2
    if not any(os.getenv(name) for name in KEY_ENVS):
        print("no provider key configured in the environment", file=sys.stderr)
        return 2

    settings = provider_settings()
    from scripts.eval_support import RequestBudget, BudgetExhausted
    if args.timeout<1 or args.max_model_calls<1:
        parser.error("positive timeout and HTTP request budget required")
    if not any(os.getenv(n) for n in settings["api_key_env"] if n):
        parser.error("selected provider credential is missing")
    model = meter()
    model.timeout = min(model.timeout,args.timeout)
    budget = RequestBudget(args.max_model_calls)
    model.transport = budget.wrap(model.transport)
    selected = [x.strip() for x in args.only.split(",") if x.strip()]
    items = [(n, f) for n, f in ITEMS if not selected or n in selected]

    if not items or set(selected)-{n for n,_ in items}:
        parser.error("unknown or empty item selection")
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = out.with_name(f"{out.stem}-{stamp}{out.suffix}")

    rows = []
    failures = 0
    auth_blocked = False
    for name, fn in items:
        if auth_blocked or budget.used>=budget.limit:
            rows.append({"item":name,"mode":"live","ok":False,"status":"skipped",
                         "model_calls":0,"input_tokens":None,"output_tokens":None,
                         "usage_reported_calls":0,"reason":"auth or HTTP budget exhausted"})
            failures += 1
            continue
        model.reset()
        started = time.perf_counter()
        before_requests = budget.used
        row = {"item": name, "provider": settings["provider"], "requested_model": settings["model"],
               "base_url": settings["base_url"], "mode": "live",
               "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        try:
            payload = fn(model)
            row.update(payload)
        except ProviderError as exc:
            if exc.status in (401,403):
                auth_blocked = True
            row.update({"ok": False, "error_category": "provider_error", "provider_status": exc.status,
                        "error_detail": _safe_detail(exc)})
        except Exception as exc:  # noqa: BLE001 - categorized, never raw payloads
            row.update({"ok": False, "error_category": type(exc).__name__,
                        "error_detail": _safe_detail(exc)})
        row["duration_ms"] = int((time.perf_counter() - started) * 1000)
        row.update(model.totals())
        row["http_requests"]=budget.used-before_requests
        rows.append(row)
        status = "PASS" if row.get("ok") else "FAIL"
        failures += 0 if row.get("ok") else 1
        print(f"{name:32s} {status} calls={row['model_calls']} "
              f"in={row['input_tokens']} out={row['output_tokens']} {row['duration_ms']}ms "
              f"{row.get('error_category','')}", flush=True)

    with out.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    total = {
        "mode": "live",
        "provider": settings["provider"],
        "requested_model": settings["model"],
        "base_url": settings["base_url"],
        "items": len(rows),
        "passed": len(rows) - failures,
        "failed": failures,
        "total_model_calls": sum(r["model_calls"] for r in rows),
        "http_requests":budget.used,
        "http_request_budget":budget.limit,
        "total_input_tokens": sum(r["input_tokens"] for r in rows if r["input_tokens"] is not None),
        "total_output_tokens": sum(r["output_tokens"] for r in rows if r["output_tokens"] is not None),
        "usage_reporting_gaps": sum(1 for r in rows if r["usage_reported_calls"] != r["model_calls"]),
        "artifact": str(out),
    }
    print(json.dumps(total, indent=2))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
