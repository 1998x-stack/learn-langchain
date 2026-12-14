"""Run actual Mini and official framework adapters; return observations only."""
import json
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from mini_langchain.agents import create_agent
from mini_langchain.agents.loop import AgentExecutor
from mini_langchain.core.messages import ToolCall, SystemMessage, HumanMessage
from mini_langchain.core.tools import tool as mini_tool
from mini_langchain.models.config import provider_settings
from mini_langchain.models.openai import OpenAIChatModel
from mini_langchain.models.transport import ProviderError
from mini_langchain.persistence import SQLiteSaver
from mini_langchain.persistence.short_memory import ThreadChat
from mini_langchain.retrieval.rag import SYSTEM as RAG_SYSTEM,evidence_record
from s11_vectorstore.code import build_store
from .meter import Meter

SYSTEM_PROMPTS={
    "concise_numeric":"Answer with the number only. No units, no explanation.",
    "structured_json":"Return only the requested JSON object.",
    "tool_user":"Use the provided tools for arithmetic. Do not compute mentally.",
    "rag_cited":RAG_SYSTEM+" Use search_knowledge when you need evidence.",
}

def connection(meter):
    if meter.transport is not None:
        return {"api_key":"fixture","model":"fixture","base_url":"https://fixture.invalid/v1","timeout":1.0}
    settings=provider_settings()
    if settings["adapter"] is not OpenAIChatModel:
        raise ValueError("comparison requires OpenAI-compatible provider")
    key=next((os.environ[n] for n in settings["api_key_env"] if n and os.getenv(n)),"")
    if not key or key=="your_api_key_here":
        raise ValueError("selected provider credential missing")
    timeout=float(os.getenv("REQUEST_TIMEOUT","60"))
    if not 0<timeout<=60:
        raise ValueError("request timeout must be within (0,60]")
    return {"api_key":key,"model":settings["model"],"base_url":settings["base_url"],"timeout":timeout}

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
            try:
                choice=result["choices"][0]
                message=choice["message"]
                if not isinstance(message,dict) or choice.get("finish_reason") not in (None,"stop","tool_calls","tool_use","end_turn"):
                    raise ValueError("invalid completion")
            except (KeyError,IndexError,TypeError,ValueError):
                raise ProviderError("invalid official completion") from None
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
            if len({c["id"] for c in calls})!=len(calls):
                raise ProviderError("duplicate official tool call ID")
            meter.model_call(elapsed, parsed, [c["name"] for c in calls])
            return ChatResult(generations=[ChatGeneration(message=OAIMessage(
                content=message.get("content") or "", tool_calls=calls))])

    return GatewayChatModel(**connection(meter))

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

def collect_evidence(messages):
    """Only successful correlated search output; omit document and query text."""
    searches=set()
    evidence={}
    for m in messages:
        role=getattr(m,"role",None) or getattr(m,"type",None)
        if role in ("assistant","ai"):
            for c in getattr(m,"tool_calls",()):
                name=c.name if isinstance(c,ToolCall) else c.get("name")
                call_id=c.id if isinstance(c,ToolCall) else c.get("id")
                if name=="search_knowledge":
                    searches.add(call_id)
        elif role=="tool" and getattr(m,"status","success")=="success" and m.tool_call_id in searches:
            try:
                # Official BaseTool preserves [] as valid empty message content;
                # non-empty record lists are JSON text. Do not accept arbitrary blocks.
                records=[] if isinstance(m.content,list) and not m.content else json.loads(m.content)
                if not isinstance(records,list):
                    raise ValueError("not evidence list")
                for item in records:
                    if not isinstance(item,dict) or not isinstance(item.get("id"),str) or not isinstance(item.get("source"),str):
                        raise ValueError("invalid evidence")
                    record={"id":item["id"],"source":item["source"]}
                    if record["id"] in evidence and evidence[record["id"]]!=record:
                        raise ValueError("conflicting evidence")
                    evidence[record["id"]]=record
            except (ValueError,TypeError,KeyError):
                raise ProviderError("invalid retrieval result in comparison") from None
    return list(evidence.values())

def run_mini(task,meter):
    model=MiniMetered(meter,**connection(meter),native_json_schema=True)
    system=SYSTEM_PROMPTS[task["system_prompt_id"]]
    kind=task["adapter"]
    if kind=="direct":
        reply=model.invoke([SystemMessage(system),HumanMessage(task["user_input"])])
        if reply.tool_calls or reply.finish_reason not in (None,"stop","end_turn"):
            raise ProviderError("incomplete direct response")
        return {"answer":reply.content,"completed":True}
    if kind=="structured":
        from mini_langchain.agents.structured import ToolStrategy
        with TemporaryDirectory() as root:
            agent=create_agent(model,[],checkpointer=SQLiteSaver(Path(root)/"cp.sqlite"),
                response_format=ToolStrategy({"total":int}),max_steps=task["maximum_steps"])
            run=agent.invoke(task["user_input"],thread_id="t",user_id="eval")
            return {"structured_response":run.structured_response,"completed":run.status=="completed"}
    if kind in ("agent","rag"):
        tools=mini_search_tools(meter) if kind=="rag" else mini_tools(meter)
        result=AgentExecutor(model,tools,max_steps=task["maximum_steps"],
            max_tool_calls=3*task["maximum_steps"]).invoke([SystemMessage(system),HumanMessage(task["user_input"])])
        return {"answer":result.answer,"completed":True,"evidence":collect_evidence(result.messages) if kind=="rag" else []}
    if kind=="memory":
        with TemporaryDirectory() as root:
            chat=ThreadChat(model,SQLiteSaver(Path(root)/"mem.sqlite"),budget=4096)
            chat.invoke(task["thread_id"],task["turn_one"])
            answer=chat.invoke(task["thread_id"],task["user_input"])
            return {"answer":answer.content,"completed":True}
    raise NotImplementedError(kind)

def run_official(task,meter):
    from langchain.agents import create_agent as official_create_agent
    from langchain_core.messages import HumanMessage as OHumanMessage,SystemMessage as OSystemMessage
    model=build_official_model(meter)
    system=SYSTEM_PROMPTS[task["system_prompt_id"]]
    kind=task["adapter"]
    config={"recursion_limit":task["maximum_steps"]*2+2}
    if kind=="direct":
        reply=model.invoke([OSystemMessage(system),OHumanMessage(task["user_input"])])
        if reply.tool_calls:
            raise ProviderError("unexpected direct tool calls")
        return {"answer":reply.content,"completed":True}
    if kind=="structured":
        from pydantic import BaseModel,ConfigDict
        from langchain.agents.structured_output import ToolStrategy
        class Report(BaseModel):
            model_config=ConfigDict(extra="forbid",strict=True)
            total:int
        graph=official_create_agent(model,tools=[],response_format=ToolStrategy(Report))
        out=graph.invoke({"messages":[OHumanMessage(task["user_input"])]},config)
        response=out.get("structured_response")
        return {"structured_response":None if response is None else response.model_dump(),"completed":response is not None}
    if kind in ("agent","rag"):
        tools=official_search_tool(meter) if kind=="rag" else official_tools(meter)
        graph=official_create_agent(model,tools=tools,system_prompt=system)
        out=graph.invoke({"messages":[OHumanMessage(task["user_input"])]},config)
        messages=out["messages"]
        last=messages[-1]
        if last.type!="ai" or last.tool_calls or not isinstance(last.content,str):
            raise ProviderError("incomplete official agent response")
        return {"answer":last.content,"completed":True,"evidence":collect_evidence(messages) if kind=="rag" else []}
    if kind=="memory":
        from langgraph.checkpoint.memory import InMemorySaver
        graph=official_create_agent(model,tools=[],checkpointer=InMemorySaver())
        config={**config,"configurable":{"thread_id":task["thread_id"]}}
        graph.invoke({"messages":[OHumanMessage(task["turn_one"])]},config)
        out=graph.invoke({"messages":[OHumanMessage(task["user_input"])]},config)
        last=out["messages"][-1]
        if last.type!="ai" or last.tool_calls or not isinstance(last.content,str):
            raise ProviderError("incomplete official memory response")
        return {"answer":last.content,"completed":True}
    raise NotImplementedError(kind)

RUNNERS={"mini":run_mini,"official":run_official}
