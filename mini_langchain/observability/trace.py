"""Metadata-only local spans. Explicit parent IDs across worker threads."""
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from time import perf_counter_ns
from dataclasses import dataclass
import json
import uuid
from mini_langchain.agents.middleware import AgentMiddleware
from mini_langchain.core.messages import AIMessage,ToolMessage

@dataclass
class Span:
    id:str
    parent_id:str | None
    kind:str
    start_ns:int
    duration_ns:int=0
    status:str="ok"
    input_tokens:int | None=None
    output_tokens:int | None=None
    outcome:str | None=None

class TraceRecorder:
    """One recorder per invocation segment, not a global tracing context."""
    def __init__(self,mode="fixture"):
        if mode not in ("fixture","live","replay"):
            raise ValueError("unknown trace mode")
        self.mode=mode
        self.trace_id=uuid.uuid4().hex
        self._origin=perf_counter_ns()
        self._current=ContextVar("span_"+self.trace_id,default=None)
        self._lock=Lock()
        self._rows=[]

    @property
    def current_id(self):
        return self._current.get()

    @contextmanager
    def span(self,kind,*,parent_id=None):
        # Only fixed operation labels from the implementation, never user strings.
        if kind not in ("agent","model","tool","retrieval","transport_attempt","report"):
            raise ValueError("unknown span kind")
        span=Span(uuid.uuid4().hex,parent_id if parent_id is not None else self.current_id,
                  kind,perf_counter_ns()-self._origin)
        token=self._current.set(span.id)
        try:
            yield span
        except BaseException:
            span.status="error"
            raise
        finally:
            span.duration_ns=perf_counter_ns()-self._origin-span.start_ns
            self._current.reset(token)
            with self._lock:
                self._rows.append({"trace_id":self.trace_id,"mode":self.mode,
                    "span_id":span.id,"parent_id":span.parent_id,"kind":span.kind,
                    "start_ns":span.start_ns,"duration_ns":span.duration_ns,
                    "status":span.status,"input_tokens":span.input_tokens,
                    "output_tokens":span.output_tokens,"outcome":span.outcome})

    def rows(self):
        with self._lock:
            return sorted((dict(row) for row in self._rows),key=lambda r:(r["start_ns"],r["span_id"]))

    def summary(self):
        rows=self.rows()
        models=[r for r in rows if r["kind"]=="model"]
        known=[r for r in models if r["input_tokens"] is not None and r["output_tokens"] is not None]
        return {"mode":self.mode,"spans":len(rows),"errors":sum(r["status"]=="error" for r in rows),
                "model_spans":len(models),"tool_spans":sum(r["kind"]=="tool" for r in rows),
                "retrieval_spans":sum(r["kind"]=="retrieval" for r in rows),
                "transport_attempts":sum(r["kind"]=="transport_attempt" for r in rows),
                "usage_known_model_spans":len(known),
                "reported_input_tokens":sum(r["input_tokens"] for r in known) if known else None,
                "reported_output_tokens":sum(r["output_tokens"] for r in known) if known else None}

    def write_jsonl(self,path):
        # Explicit export, caller chooses private destination. Never auto-upload live data.
        with open(path,"x",encoding="utf-8") as out:
            for row in self.rows():
                out.write(json.dumps(row,allow_nan=False)+"\n")

class TraceMiddleware(AgentMiddleware):
    def __init__(self,recorder,*,parent_id=None):
        self.recorder,self.parent_id=recorder,parent_id

    def wrap_model_call(self,request,handler):
        with self.recorder.span("model",parent_id=self.parent_id) as span:
            response=handler(request)
            if isinstance(response,AIMessage) and response.usage is not None:
                span.input_tokens=response.usage.input_tokens
                span.output_tokens=response.usage.output_tokens
            return response

    def wrap_tool_call(self,request,handler):
        with self.recorder.span("tool",parent_id=self.parent_id) as span:
            result=handler(request)
            if isinstance(result,ToolMessage):
                span.outcome=result.status
            return result
