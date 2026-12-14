"""Transport admission, response counts and execution evidence."""
from dataclasses import dataclass,field
from threading import Lock
from typing import Any
from scripts.eval_support import RequestBudget,BudgetExhausted
from mini_langchain.models.transport import post_json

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
    transport: Any = None
    emit: Any = None
    _lock: Any = field(default_factory=Lock, repr=False)

    def request(self, url, headers, payload, timeout, *, transport=None):
        with self._lock:
            if self.request_limit is not None and self.http_requests >= self.request_limit:
                raise BudgetExhausted("per-task request limit exhausted")
            if self.budget is not None:
                self.budget.reserve()
            self.http_requests += 1
            attempt=self.http_requests
            if self.emit:
                self.emit('request_admitted',attempt=attempt)
        try:
            result=(transport or self.transport or post_json)(url,headers,payload,timeout)
            if self.emit:
                self.emit('request_finished',attempt=attempt,ok=True)
            return result
        except Exception:
            with self._lock:
                self.failed_http_requests += 1
                if self.emit:
                    self.emit('request_finished',attempt=attempt,ok=False)
            raise

    def model_call(self, ms, usage, requested_calls=()):
        with self._lock:
            self.model_calls += 1
            self.model_latency_ms.append(ms)
            if usage is not None:
                self.usage_known += 1
                self.input_tokens += usage.input_tokens
                self.output_tokens += usage.output_tokens
            self.tool_batches.append(list(requested_calls))
            self.tool_requests.extend(requested_calls)
            if self.emit:
                self.emit("model_reply",model_call=self.model_calls,tool_requests=len(requested_calls),
                          input_tokens=None if usage is None else usage.input_tokens,
                          output_tokens=None if usage is None else usage.output_tokens)

    def tool_exec(self, name, arguments, ok):
        with self._lock:
            self.tool_executions += 1
            self.tool_arguments.append({"name": name, "args": arguments})
            if not ok:
                self.tool_errors += 1
            if self.emit:
                self.emit('tool_execution',execution=self.tool_executions,ok=bool(ok))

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

    def evidence(self):
        # Search query text is not needed for scoring.
        return {"tool_batches":[list(b) for b in self.tool_batches],
                "tool_arguments":[{"name":e["name"],"args":dict(e["args"]) if e["name"] in ("add","multiply") else {}}
                                  for e in self.tool_arguments],
                "tool_requests":list(self.tool_requests),"tool_executions":self.tool_executions,
                "tool_errors":self.tool_errors}
