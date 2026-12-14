"""Paired evaluation: mini_langchain vs official LangChain/LangGraph.

Controlled design
-----------------
* one provider, one endpoint, one model ID, one timeout on both sides;
* the official group wraps the *same* wire payloads (same JSON, same tool
  schema shape) in ``langchain.agents.create_agent`` through a thin
  ``BaseChatModel`` adapter, so the measured difference is agent/graph
  machinery, not a different HTTP client;
* identical tool names, descriptions, docstrings and scalar arguments;
* identical system prompts, step bounds and tool bounds;
* sampling parameters are left at provider defaults on both sides because the
  mini adapter intentionally exposes no temperature/seed surface.

Uncontrolled variables are recorded in the artifact: provider routing and
server-side latency, non-deterministic sampling, and the pydantic-based tool
schema that official LangChain derives from a function signature.

Run: python scripts/run_framework_evaluation.py --live [--repetitions 2]
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Any, TypedDict
import operator
import re

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mini_langchain.agents import create_agent  # noqa: E402
from mini_langchain.agents.loop import AgentExecutor  # noqa: E402
from mini_langchain.core.messages import AIMessage, ToolCall, ToolMessage  # noqa: E402
from mini_langchain.core.tools import tool as mini_tool  # noqa: E402
from mini_langchain.graph import END, START, StateGraph  # noqa: E402
from mini_langchain.models.config import provider_settings  # noqa: E402
from mini_langchain.models.openai import OpenAIChatModel  # noqa: E402
from mini_langchain.models.transport import ProviderError, post_json  # noqa: E402
from mini_langchain.persistence import SQLiteSaver  # noqa: E402
from mini_langchain.persistence.short_memory import ThreadChat  # noqa: E402
from mini_langchain.retrieval.rag import SYSTEM as RAG_SYSTEM  # noqa: E402
from mini_langchain.retrieval.rag import check_citations, evidence_record  # noqa: E402
from s11_vectorstore.code import build_store  # noqa: E402
from scripts.eval_support import RequestBudget, BudgetExhausted
from threading import Lock

TASKS_FILE = ROOT / "datasets" / "framework_evaluation" / "tasks.json"
SYSTEM_PROMPTS = {
    "concise_numeric": "Answer with the number only. No units, no explanation.",
    "structured_json": "Return only the requested JSON object.",
    "tool_user": "Use the provided tools for arithmetic. Do not compute mentally.",
    "rag_cited": RAG_SYSTEM + " Use search_knowledge when you need evidence.",
}


# --------------------------------------------------------------------------- #
# metering
# --------------------------------------------------------------------------- #
@dataclass
class Meter:
    label: str
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    usage_known: int = 0
    model_latency_ms: list[int] = field(default_factory=list)
    tool_executions: int = 0
    tool_requests: list[str] = field(default_factory=list)
    tool_arguments: list[dict] = field(default_factory=list)
    tool_errors: int = 0
    retries: int = 0
    budget: RequestBudget | None = None
    request_limit: int | None = None
    http_requests: int = 0
    failed_http_requests: int = 0
    tool_batches: list = field(default_factory=list)
    _lock: Any = field(default_factory=Lock, repr=False)

    def request(self, url, headers, payload, timeout, *, transport=None):
        with self._lock:
            if self.request_limit is not None and self.http_requests >= self.request_limit:
                raise BudgetExhausted("per-task request limit exhausted")
            if self.budget is not None:
                self.budget.reserve()
            self.http_requests += 1
        try:
            return (transport or post_json)(url, headers, payload, timeout)
        except Exception:
            with self._lock:
                self.failed_http_requests += 1
            raise

    def model_call(self, ms, usage, requested_calls=()):
        self.model_calls += 1
        self.model_latency_ms.append(ms)
        if usage is not None:
            self.usage_known += 1
            self.input_tokens += usage.input_tokens
            self.output_tokens += usage.output_tokens
        self.tool_batches.append(list(requested_calls))
        for name in requested_calls:
            self.tool_requests.append(name)

    def tool_exec(self, name, arguments, ok):
        with self._lock:
            self.tool_executions += 1
            self.tool_arguments.append({"name": name, "args": arguments})
            if not ok:
                self.tool_errors += 1

    def as_dict(self):
        return {
            "model_calls": self.model_calls,
            "http_requests": self.http_requests,
            "failed_http_requests": self.failed_http_requests,
            "tool_requests": list(self.tool_requests),
            "tool_executions": self.tool_executions,
            "tool_errors": self.tool_errors,
            "input_tokens": self.input_tokens if self.usage_known == self.model_calls and self.model_calls else None,
            "output_tokens": self.output_tokens if self.usage_known == self.model_calls and self.model_calls else None,
            "usage_known_model_calls": self.usage_known,
            "model_latency_ms": list(self.model_latency_ms),
            "retry_count": self.retries,
        }


class MiniMetered(OpenAIChatModel):
    def __init__(self, meter: Meter, **kwargs):
        super().__init__(transport=meter.request, **kwargs)
        self.meter = meter

    def _request(self, messages, schemas, *, response_format=None):
        started = time.perf_counter()
        reply = super()._request(messages, schemas, response_format=response_format)
        self.meter.model_call(int((time.perf_counter() - started) * 1000), reply.usage,
                              [c.name for c in reply.tool_calls])
        return reply


def build_official_model(meter: Meter):
    """Official BaseChatModel over the identical HTTP payload."""
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage as OAIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult
    from pydantic import Field

    class GatewayChatModel(BaseChatModel):
        api_key: str = Field(repr=False, exclude=True)
        model: str
        base_url: str
        timeout: float = 60.0
        bound_tools: tuple = ()

        @property
        def _llm_type(self):
            return "gateway-openai-compatible"

        def bind_tools(self, tools, *, tool_choice=None, **kwargs):
            schemas = []
            for item in tools:
                schema = getattr(item, "tool_call_schema", None) or getattr(item, "args_schema", None)
                if schema is None:
                    raise TypeError("tool without a schema")
                parameters = schema.model_json_schema() if hasattr(schema, "model_json_schema") else schema
                schemas.append({"type": "function", "function": {
                    "name": item.name,
                    "description": item.description or "",
                    "parameters": parameters}})
            return self.model_copy(update={"bound_tools": tuple(schemas)})

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            wire = []
            for message in messages:
                role = {"system": "system", "human": "user", "ai": "assistant", "tool": "tool"}[message.type]
                content = message.content if isinstance(message.content, str) else json.dumps(message.content)
                entry = {"role": role, "content": content}
                if message.type == "ai" and getattr(message, "tool_calls", None):
                    entry["tool_calls"] = [{"id": call["id"], "type": "function",
                                            "function": {"name": call["name"],
                                                         "arguments": json.dumps(call["args"])}}
                                           for call in message.tool_calls]
                if message.type == "tool":
                    entry["tool_call_id"] = message.tool_call_id
                wire.append(entry)
            payload = {"model": self.model, "messages": wire, "stream": False}
            if self.bound_tools:
                payload["tools"] = list(self.bound_tools)
            started = time.perf_counter()
            result = meter.request(self.base_url.rstrip("/") + "/chat/completions",
                               {"Authorization": f"Bearer {self.api_key}"}, payload, self.timeout)
            elapsed = int((time.perf_counter() - started) * 1000)
            choice = result["choices"][0]
            message = choice["message"]
            calls = []
            for call in message.get("tool_calls") or []:
                try:
                    raw = ToolCall.from_wire(call)
                    args = raw.args
                except (TypeError, ValueError, KeyError, RecursionError) as exc:
                    raise ProviderError("invalid official comparison tool envelope") from None
                calls.append({"name": raw.name, "args": args,
                              "id": raw.id, "type": "tool_call"})
            usage = result.get("usage")
            from mini_langchain.core.messages import Usage, parse_usage
            parsed = parse_usage(usage, input_key="prompt_tokens", output_key="completion_tokens")
            meter.model_call(elapsed, parsed, [c["name"] for c in calls])
            return ChatResult(generations=[ChatGeneration(message=OAIMessage(
                content=message.get("content") or "", tool_calls=calls))])

    settings = provider_settings()
    key = ""
    for name in settings["api_key_env"]:
        if name and os.getenv(name):
            key = os.environ[name]
            break
    return GatewayChatModel(api_key=key, model=settings["model"],
                            base_url=settings["base_url"],
                            timeout=float(os.getenv("REQUEST_TIMEOUT", "60")))


# --------------------------------------------------------------------------- #
# tools (identical names/descriptions/arguments on both sides)
# --------------------------------------------------------------------------- #
def mini_tools(meter: Meter):
    @mini_tool
    def add(a: int, b: int) -> int:
        """Add two integers and return the sum."""
        meter.tool_exec("add", {"a": a, "b": b}, True)
        return a + b

    @mini_tool
    def multiply(a: int, b: int) -> int:
        """Multiply two integers and return the product."""
        meter.tool_exec("multiply", {"a": a, "b": b}, True)
        return a * b

    return [add, multiply]


def official_tools(meter: Meter):
    from langchain_core.tools import tool as official_tool

    @official_tool
    def add(a: int, b: int) -> int:
        """Add two integers and return the sum."""
        meter.tool_exec("add", {"a": a, "b": b}, True)
        return a + b

    @official_tool
    def multiply(a: int, b: int) -> int:
        """Multiply two integers and return the product."""
        meter.tool_exec("multiply", {"a": a, "b": b}, True)
        return a * b

    return [add, multiply]


def _search(query):
    retriever = build_store().as_retriever(k=3, min_score=0.01, require_lexical_overlap=True)
    return [evidence_record(doc) for doc in retriever.invoke(query)]


def mini_search_tools(meter: Meter):
    @mini_tool
    def search_knowledge(query: str) -> list:
        """Search the local technical corpus; returns evidence records with chunk IDs."""
        records = _search(query)
        meter.tool_exec("search_knowledge", {"query": query}, True)
        return records

    return [search_knowledge]


def official_search_tool(meter: Meter):
    from langchain_core.tools import tool as official_tool

    @official_tool
    def search_knowledge(query: str) -> list:
        """Search the local technical corpus; returns evidence records with chunk IDs."""
        records = _search(query)
        meter.tool_exec("search_knowledge", {"query": query}, True)
        return records

    return [search_knowledge]


# --------------------------------------------------------------------------- #
# task adapters
# --------------------------------------------------------------------------- #
def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9\.\-]+", " ", (text or "").casefold()).strip()


def evaluate_answer(task, answer, meter):
    expected = task["expected_answer"]
    norm = normalize(answer)
    exact = norm == normalize(expected)
    contains = bool(re.search(r"(?<![a-z0-9])" + re.escape(normalize(expected)) +
                              r"(?![a-z0-9])", norm))
    if task["adapter"] == "rag":
        success = contains
    elif task["adapter"] == "memory":
        success = exact
    else:
        numbers = re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])", answer or "")
        wanted = task.get("expected_numbers", [expected])
        success = sorted(numbers) == sorted(wanted)
    return {"answer": (answer or "")[:400], "exact_match": exact,
            "answer_contains_expected": contains, "success": success}


def rag_success(task, answer, citations, valid, evidence):
    if task["expected_behavior"] == "abstain":
        return valid and answer.strip() == "INSUFFICIENT_EVIDENCE" and not citations
    sources = {evidence[c].get("source") or c.split("#",1)[0]
               for c in citations if c in evidence}
    return (valid and evaluate_answer(task, answer, None)["success"]
            and set(task["expected_evidence_ids"]) <= sources)


def agent_success(task, meter):
    wanted = set(task["expected_tool_names"])
    got = set(meter.tool_requests)
    if wanted != got or not wanted <= {e["name"] for e in meter.tool_arguments}:
        return False
    if task.get("expected_tool_arguments") and not _arguments_ok(task, meter):
        return False
    if task["category"] == "single_tool":
        return meter.tool_executions == 1
    if task["category"] == "multi_tool":
        return meter.tool_executions == 2 and any(set(batch) == wanted and len(batch)==2
                                                  for batch in meter.tool_batches)
    if task["category"] == "agent_loop":
        batches = [batch for batch in meter.tool_batches if batch]
        return batches == [["add"],["multiply"]] and meter.tool_executions == 2
    return True


def run_mini(task, meter):
    settings = provider_settings()
    key = ""
    for name in settings["api_key_env"]:
        if name and os.getenv(name):
            key = os.environ[name]
            break
    model = MiniMetered(meter, api_key=key, model=settings["model"], base_url=settings["base_url"],
                        timeout=float(os.getenv("REQUEST_TIMEOUT", "60")), native_json_schema=True)
    system = SYSTEM_PROMPTS[task["system_prompt_id"]]
    kind = task["adapter"]
    details = {"framework": "mini", "structured_validity": None, "citations": []}

    if kind == "direct":
        from mini_langchain.core.messages import SystemMessage, HumanMessage
        reply = model.invoke([SystemMessage(system), HumanMessage(task["user_input"])])
        details.update(evaluate_answer(task, reply.content, meter))
        details["completed"] = True
    elif kind == "structured":
        from mini_langchain.agents.structured import ToolStrategy
        with TemporaryDirectory() as root:
            agent = create_agent(model, [], checkpointer=SQLiteSaver(Path(root) / "cp.sqlite"),
                                 response_format=ToolStrategy({"total": int}),
                                 max_steps=task["maximum_steps"])
            run = agent.invoke(task["user_input"], thread_id="t", user_id="eval")
            response = run.structured_response
            details["structured_validity"] = isinstance(response, dict) and set(response) == {"total"} \
                and type(response.get("total")) is int
            details["structured_response"] = response
            details["success"] = bool(details["structured_validity"]) and response.get("total") == int(task["expected_answer"])
            details["completed"] = run.status == "completed"
    elif kind in ("agent", "rag"):
        tools = mini_tools(meter)
        prompt = system
        if kind == "rag":
            tools = mini_search_tools(meter)
            prompt = SYSTEM_PROMPTS["rag_cited"]
        # maximum_steps bounds model turns on both sides. The mini loop also
        # enforces an explicit tool-call cap; it is set generously so the turn
        # bound, not the tool cap, is what both frameworks apply.
        agent = AgentExecutor(model, tools, max_steps=task["maximum_steps"],
                              max_tool_calls=3 * task["maximum_steps"])
        result = agent.invoke([__import__("mini_langchain.core.messages", fromlist=["SystemMessage"])
                               .SystemMessage(prompt),
                               __import__("mini_langchain.core.messages", fromlist=["HumanMessage"])
                               .HumanMessage(task["user_input"])])
        details["completed"] = True
        details.update(evaluate_answer(task, result.answer, meter))
        if kind == "rag":
            evidence = {}
            for message in result.messages:
                if isinstance(message, ToolMessage) and message.status == "success":
                    try:
                        for record in json.loads(message.content):
                            evidence[record["id"]] = record
                    except (TypeError, ValueError, KeyError):
                        continue
            citations, valid = check_citations(result.answer, list(evidence.values()))
            details["citations"] = list(citations)
            details["citations_valid"] = valid
            details["evidence_ids"] = sorted(evidence)
            details["success"] = rag_success(task, result.answer, citations, valid, evidence)
        details["success"] = bool(details["success"] and agent_success(task,meter))
        details["tool_calls"] = result.tool_calls
    elif kind == "memory":
        with TemporaryDirectory() as root:
            chat = ThreadChat(model, SQLiteSaver(Path(root) / "mem.sqlite"), budget=4096)
            chat.invoke(task["thread_id"], task["turn_one"])
            second = chat.invoke(task["thread_id"], task["user_input"])
            details.update(evaluate_answer(task, second.content, meter))
            details["completed"] = True
    else:
        raise NotImplementedError(kind)
    return details


def run_official(task, meter):
    from langchain.agents import create_agent as official_create_agent
    from langchain_core.messages import HumanMessage as OHumanMessage
    from langchain_core.messages import SystemMessage as OSystemMessage

    model = build_official_model(meter)
    system = SYSTEM_PROMPTS[task["system_prompt_id"]]
    kind = task["adapter"]
    details = {"framework": "official", "structured_validity": None, "citations": []}

    if kind == "direct":
        reply = model.invoke([OSystemMessage(system), OHumanMessage(task["user_input"])])
        details.update(evaluate_answer(task, reply.content, meter))
        details["completed"] = True
    elif kind == "structured":
        from pydantic import BaseModel

        from pydantic import ConfigDict
        from langchain.agents.structured_output import ToolStrategy
        class Report(BaseModel):
            model_config = ConfigDict(extra="forbid", strict=True)
            total: int

        graph = official_create_agent(model, tools=[], response_format=ToolStrategy(Report))
        output = graph.invoke({"messages": [OHumanMessage(task["user_input"])]},
                              {"recursion_limit": task["maximum_steps"] * 2 + 2})
        response = output.get("structured_response")
        total = getattr(response, "total", None)
        details["structured_validity"] = type(total) is int
        details["structured_response"] = None if total is None else {"total": total}
        details["success"] = type(total) is int and total == int(task["expected_answer"])
        details["completed"] = True
    elif kind in ("agent", "rag"):
        tools = official_tools(meter)
        prompt = system
        if kind == "rag":
            tools = official_search_tool(meter)
            prompt = SYSTEM_PROMPTS["rag_cited"]
        graph = official_create_agent(model, tools=tools, system_prompt=prompt)
        output = graph.invoke({"messages": [OHumanMessage(task["user_input"])]},
                              {"recursion_limit": task["maximum_steps"] * 2 + 2})
        messages = output["messages"]
        answer = next((m.content for m in reversed(messages)
                       if type(m).__name__ == "AIMessage" and isinstance(m.content, str) and m.content), "")
        details["completed"] = True
        details.update(evaluate_answer(task, answer, meter))
        if kind == "rag":
            evidence = {}
            for message in messages:
                if type(message).__name__ == "ToolMessage" and getattr(message,"status","success") == "success":
                    try:
                        for record in json.loads(message.content):
                            evidence[record["id"]] = record
                    except (TypeError, ValueError, KeyError):
                        continue
            citations, valid = check_citations(answer, list(evidence.values()))
            details["citations"] = list(citations)
            details["citations_valid"] = valid
            details["evidence_ids"] = sorted(evidence)
            details["success"] = rag_success(task, answer, citations, valid, evidence)
        details["success"] = bool(details["success"] and agent_success(task,meter))
        details["tool_calls"] = meter.tool_executions
    elif kind == "memory":
        from langgraph.checkpoint.memory import InMemorySaver
        graph = official_create_agent(model, tools=[], checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": task["thread_id"]}}
        graph.invoke({"messages": [OHumanMessage(task["turn_one"])]}, config)
        output = graph.invoke({"messages": [OHumanMessage(task["user_input"])]}, config)
        messages = output["messages"]
        answer = next((m.content for m in reversed(messages)
                       if type(m).__name__ == "AIMessage" and isinstance(m.content, str) and m.content), "")
        details.update(evaluate_answer(task, answer, meter))
        details["completed"] = True
    else:
        raise NotImplementedError(kind)
    return details


RUNNERS = {"mini": run_mini, "official": run_official}


# --------------------------------------------------------------------------- #
# deterministic local comparisons (no model, no network)
# --------------------------------------------------------------------------- #
class TaskGraphState(TypedDict):
    numbers: list
    squares: Annotated[list, operator.add]
    total: int


def deterministic_mini():
    graph = (StateGraph(TaskGraphState)
             .add_node("dispatch", lambda s: {})
             .add_node("left", lambda s: {"squares": [n * n for n in s["numbers"][:2]]})
             .add_node("right", lambda s: {"squares": [n * n for n in s["numbers"][2:]]})
             .add_node("total", lambda s: {"total": sum(s["squares"])})
             .add_edge(START, "dispatch")
             .add_conditional_edges("dispatch", lambda s: ["left", "right"])
             .add_edge(["left", "right"], "total")
             .add_edge("total", END)
             .compile())
    steps = list(graph.stream_steps({"numbers": [2, 3, 4], "squares": []}))
    return {"supersteps": len(steps), "node_tasks": sum(len(s.tasks) for s in steps),
            "final_total": steps[-1].state["total"]}


def deterministic_official():
    from langgraph.graph import StateGraph as OGraph, START as OSTART, END as OEND

    builder = OGraph(TaskGraphState)
    builder.add_node("dispatch", lambda s: {})
    builder.add_node("left", lambda s: {"squares": [n * n for n in s["numbers"][:2]]})
    builder.add_node("right", lambda s: {"squares": [n * n for n in s["numbers"][2:]]})
    builder.add_node("total", lambda s: {"total": sum(s["squares"])})
    builder.add_edge(OSTART, "dispatch")
    builder.add_conditional_edges("dispatch", lambda s: ["left", "right"])
    builder.add_edge(["left", "right"], "total")
    builder.add_edge("total", OEND)
    graph = builder.compile()
    events = list(graph.stream({"numbers": [2, 3, 4], "squares": []}, stream_mode="debug"))
    tasks = sum(1 for event in events if event["type"] == "task")
    final = graph.invoke({"numbers": [2, 3, 4], "squares": []})
    return {"node_tasks": tasks, "final_total": final["total"],
            "note": "debug stream reports per-task events; no per-barrier event is exposed"}


def deterministic_approval():
    """An unapproved side effect must be zero under both frameworks."""
    effects = []

    def official():
        from langchain.agents import create_agent as official_create_agent
        from langchain_core.language_models.chat_models import BaseChatModel
        from langchain_core.messages import AIMessage as OAIMessage, HumanMessage as OHumanMessage
        from langchain_core.outputs import ChatGeneration, ChatResult
        from langchain_core.tools import tool as official_tool

        @official_tool
        def save_note(text: str) -> str:
            """Save an approved note."""
            effects.append(text)
            return "saved"

        class Scripted(BaseChatModel):
            index: int = 0

            @property
            def _llm_type(self):
                return "scripted"

            def bind_tools(self, tools, **kwargs):
                return self

            def _generate(self, messages, stop=None, run_manager=None, **kwargs):
                reply = OAIMessage(content="", tool_calls=[
                    {"name": "save_note", "args": {"text": "approved"}, "id": "n1", "type": "tool_call"}])
                return ChatResult(generations=[ChatGeneration(message=reply)])

        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.types import Command
        graph = official_create_agent(Scripted(), tools=[save_note],
                                      interrupt_before=["tools"],
                                      checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "a"}}
        graph.invoke({"messages": [OHumanMessage("save a note")]}, config)
        before = len(effects)
        graph.invoke(Command(resume=True), config)
        return before, len(effects)

    def mini():
        from mini_langchain.models.fake import FakeChatModel

        @mini_tool
        def save_note(text: str) -> str:
            """Save an approved note."""
            effects.append(text)
            return "saved"

        with TemporaryDirectory() as root:
            agent = create_agent(
                FakeChatModel([AIMessage("", tool_calls=(
                    ToolCall.create("n1", "save_note", {"text": "approved"}),)),
                    AIMessage("done")]),
                [save_note], checkpointer=SQLiteSaver(Path(root) / "cp.sqlite"),
                approval_tools=["save_note"])
            paused = agent.invoke("save a note", thread_id="a", user_id="eval")
            before = len(effects)
            resumed = agent.resume("a", user_id="eval", expected_version=paused.version,
                                   run_id=paused.run_id, decisions={"n1": "approve"})
            return before, len(effects), resumed.status

    effects.clear()
    official_before, official_after = official()
    effects.clear()
    mini_before, mini_after, mini_status = mini()
    return {
        "mini": {"effects_before_approval": mini_before, "effects_after_approval": mini_after,
                 "final_status": mini_status},
        "official": {"effects_before_approval": official_before,
                     "effects_after_resume": official_after},
        "unapproved_effects": {"mini": mini_before, "official": official_before},
    }


# --------------------------------------------------------------------------- #
# aggregation
# --------------------------------------------------------------------------- #
def latency_stats(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return {"n": 0}
    def pct(p):
        index = min(len(values) - 1, max(0, int(round(p * (len(values) - 1)))))
        return values[index]
    return {"n": len(values), "mean": round(statistics.fmean(values), 1),
            "median": round(statistics.median(values), 1), "min": values[0],
            "max": values[-1], "p95": pct(0.95),
            "p95_note": "unstable below 20 samples" if len(values) < 20 else None}


def aggregate(rows):
    summary = {}
    for framework in ("mini", "official"):
        scheduled = [r for r in rows if r["framework"] == framework]
        attempted = [r for r in scheduled if r.get("status") != "skipped"]
        subset = [r for r in attempted if not r.get("error_category")]
        if not scheduled:
            continue
        latencies = [ms for r in attempted for ms in r.get("model_latency_ms", [])]
        summary[framework] = {
            "scheduled": len(scheduled),
            "skipped": len(scheduled)-len(attempted),
            "attempted": len(attempted),
            "errored": len(attempted) - len(subset),
            "success_rate": round(sum(1 for r in subset if r.get("success")) / len(attempted), 4) if attempted else None,
            "exact_match_rate": round(sum(1 for r in subset if r.get("exact_match")) / len(attempted), 4) if attempted else None,
            "completion_rate": round(sum(1 for r in subset if r.get("completed")) / len(attempted), 4) if attempted else None,
            "structured_validity_rate": _rate(subset, "structured_validity"),
            "citation_validity_rate": _rate(subset, "citations_valid"),
            "model_calls": sum(r.get("model_calls", 0) for r in attempted),
            "http_requests": sum(r.get("http_requests", 0) for r in attempted),
            "failed_http_requests": sum(r.get("failed_http_requests", 0) for r in attempted),
            "tool_executions": sum(r.get("tool_executions", 0) for r in attempted),
            "input_tokens": _sum_or_none(attempted, "input_tokens"),
            "output_tokens": _sum_or_none(attempted, "output_tokens"),
            "usage_known_model_calls": sum(r.get("usage_known_model_calls", 0) for r in attempted),
            "model_latency_ms": latency_stats(latencies),
        }
    return summary


def _rate(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    return round(sum(1 for v in values if v) / len(values), 4) if values else None


def _sum_or_none(rows, key):
    values = [r.get(key) for r in rows]
    if not values or any(v is None for v in values):
        return None
    return sum(values)


def tool_accuracy(rows, tasks):
    """Correct tool selection and argument accuracy, with an explicit denominator."""
    expected_by_id = {t["task_id"]: t for t in tasks}
    out = {}
    for framework in ("mini", "official"):
        rows_f = [r for r in rows if r["framework"] == framework and r.get("status") != "skipped"]
        with_tools = [r for r in rows_f if expected_by_id[r["task_id"]]["expected_tool_names"]]
        selection = 0
        arguments = 0
        argument_tasks = 0
        for row in with_tools:
            task = expected_by_id[row["task_id"]]
            wanted = set(task["expected_tool_names"])
            got = set(row.get("tool_requests", []))
            if wanted == got and not row.get("error_category"):
                selection += 1
            if task.get("expected_tool_arguments"):
                argument_tasks += 1
                if row.get("tool_arguments_ok") and not row.get("error_category"):
                    arguments += 1
        out[framework] = {
            "tasks_with_expected_tools": len(with_tools),
            "correct_tool_selection_rate": round(selection / len(with_tools), 4) if with_tools else None,
            "tasks_with_labeled_arguments": argument_tasks,
            "tool_argument_accuracy": round(arguments / argument_tasks, 4) if argument_tasks else None,
        }
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="required: real provider inference")
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--out", default="experiments/framework_evaluation/results/paired.jsonl")
    parser.add_argument("--max-model-calls", type=int, default=120,
                        help="hard budget guard across the whole run")
    parser.add_argument("--only-tasks", default="",
                        help="comma separated task ids (subset re-run)")
    args = parser.parse_args(argv)
    if not args.live:
        print("refusing to run without --live", file=sys.stderr)
        return 2

    tasks = json.loads(TASKS_FILE.read_text(encoding="utf-8"))["tasks"]
    wanted = {t.strip() for t in args.only_tasks.split(",") if t.strip()}
    if wanted:
        tasks = [t for t in tasks if t["task_id"] in wanted]
    settings = provider_settings()
    if not tasks or args.repetitions < 1 or args.max_model_calls < 1:
        parser.error("select existing tasks and positive repetitions/request budget")
    if settings["adapter"] is not OpenAIChatModel:
        parser.error("paired evaluation requires the OpenAI-compatible adapter")
    if not any(os.getenv(n) for n in settings["api_key_env"] if n):
        parser.error("selected provider credential is missing")
    rows = []
    budget = RequestBudget(args.max_model_calls)
    auth_blocked = False
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = out.with_name(f"{out.stem}-{stamp}{out.suffix}")

    for repetition in range(args.repetitions):
        for task in tasks:
            for framework in task["applicable_frameworks"]:
                if auth_blocked or budget.used >= budget.limit:
                    rows.append({"task_id": task["task_id"], "framework": framework,
                                 "repetition": repetition, "status": "skipped",
                                 "reason": "authentication failed" if auth_blocked else "HTTP request budget exhausted"})
                    continue
                meter = Meter(label=f"{framework}:{task['task_id']}",budget=budget,
                              request_limit=task["maximum_steps"])
                started = time.perf_counter()
                try:
                    details = RUNNERS[framework](task, meter)
                    record = {"status": "passed" if details.get("success") else "failed"}
                except ProviderError as exc:
                    if exc.status in (401,403):
                        auth_blocked = True
                    details = {"framework": framework, "error_category": "provider_error",
                               "provider_status": exc.status}
                    record = {"status": "error"}
                except Exception as exc:  # noqa: BLE001 - categorized
                    details = {"framework": framework, "error_category": type(exc).__name__,
                               "error_detail": "see exception category; raw text omitted"}
                    record = {"status": "error"}
                meter_dict = meter.as_dict()
                row = {"task_id": task["task_id"], "category": task["category"],
                       "framework": framework, "repetition": repetition,
                       "latency_ms": int((time.perf_counter() - started) * 1000),
                       **meter_dict, **details, **record}
                row["tool_arguments_ok"] = _arguments_ok(task, meter)
                rows.append(row)
                print(f"rep{repetition} {task['task_id']:26s} {framework:9s} {row['status']:7s} "
                      f"calls={row['model_calls']} tools={row['tool_executions']} "
                      f"{row['latency_ms']}ms {row.get('error_category','')}", flush=True)

    with out.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    deterministic = {}
    for name, fn in (("graph_supersteps", lambda: {"mini": deterministic_mini(),
                                                  "official": deterministic_official()}),
                     ("approval_boundary", deterministic_approval)):
        try:
            deterministic[name] = fn()
        except Exception as exc:  # noqa: BLE001
            deterministic[name] = {"error": type(exc).__name__, "detail": str(exc)[:160]}

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit_sha": os.popen("git rev-parse HEAD").read().strip(),
        "provider": settings["provider"],
        "model": settings["model"],
        "base_url": settings["base_url"],
        "repetitions": args.repetitions,
        "tasks": len(tasks),
        "http_requests_used": budget.used,
        "model_calls_used": sum(r.get("model_calls",0) for r in rows),
        "scoring_version": "2.0",
        "model_call_budget": args.max_model_calls,
        "uncontrolled_variables": [
            "provider routing and server-side latency",
            "non-deterministic sampling (no temperature/seed on either side)",
            "official tool schemas are derived from pydantic signatures",
        ],
        "summary": aggregate(rows),
        "tool_accuracy": tool_accuracy(rows, tasks),
        "deterministic_local": deterministic,
        "rows": len(rows),
        "artifact": str(out),
    }
    report_path = out.with_suffix(".report.json")
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("summary", "tool_accuracy", "deterministic_local",
                                             "model_calls_used")}, indent=2))
    print(f"rows: {out}")
    print(f"report: {report_path}")
    return 1 if any(r["status"] in ("error","skipped") for r in rows) else 0


def _arguments_ok(task, meter):
    wanted = task.get("expected_tool_arguments") or {}
    if not wanted:
        return None
    by_tool = {}
    for entry in meter.tool_arguments:
        by_tool.setdefault(entry["name"], []).append(entry["args"])
    for name, expected in wanted.items():
        calls = by_tool.get(name)
        if not calls:
            return False
        if not any(all(call.get(arg) == value for arg, value in expected.items()) for call in calls):
            return False
    return True


if __name__ == "__main__":
    raise SystemExit(main())
