"""Model-driven bounded tool loop, before introducing LangGraph."""
from dataclasses import dataclass
from mini_langchain.core.messages import AIMessage, BaseMessage, ToolMessage, normalize_input
from mini_langchain.core.tools import ToolRegistry
from mini_langchain.core.runnable import Runnable, ensure_config

class AgentProtocolError(RuntimeError):
    pass

class AgentLimitError(RuntimeError):
    def __init__(self, reason, messages):
        super().__init__(reason)
        self.messages = tuple(messages)

@dataclass(frozen=True)
class AgentResult:
    messages: tuple[BaseMessage, ...]
    model_calls: int
    tool_calls: int

    @property
    def answer(self):
        return self.messages[-1].content

def validate_history(messages):
    """Require one matching tool result per call before the next model turn."""
    seen, pending = set(), set()
    for m in messages:
        if isinstance(m, ToolMessage):
            if m.tool_call_id not in pending:
                raise AgentProtocolError("orphan or repeated tool result")
            pending.remove(m.tool_call_id)
            continue
        if pending:
            raise AgentProtocolError("missing tool results before next message")
        if isinstance(m, AIMessage):
            for call in m.tool_calls:
                if call.id in seen:
                    raise AgentProtocolError("duplicate tool call ID")
                seen.add(call.id)
                pending.add(call.id)
    if pending:
        raise AgentProtocolError("history ends with unresolved tool calls")
    return seen

class AgentExecutor(Runnable):
    def __init__(self, model, tools, *, max_steps=10, max_tool_calls=20, max_result_chars=12000):
        for n in (max_steps, max_tool_calls, max_result_chars):
            if type(n) is not int or n < 1:
                raise ValueError("limits must be positive integers")
        self.registry = ToolRegistry(tools)
        self.model = model.bind_tools(list(self.registry.tools.values()))
        self.max_steps, self.max_tool_calls = max_steps, max_tool_calls
        self.max_result_chars = max_result_chars

    def invoke(self, input, config=None):
        messages = normalize_input(input)
        seen = validate_history(messages)
        cfg = ensure_config(config)
        count = 0
        for step in range(1, self.max_steps + 1):
            response = self.model.invoke(list(messages), ensure_config(cfg))
            if not isinstance(response, AIMessage):
                raise AgentProtocolError("expected AIMessage")
            messages.append(response)
            if not response.tool_calls:
                if response.finish_reason not in (None, "stop", "end_turn"):
                    raise AgentProtocolError("model did not finish normally")
                return AgentResult(tuple(messages), step, count)
            ids = [call.id for call in response.tool_calls]
            if len(set(ids)) != len(ids) or seen.intersection(ids):
                raise AgentProtocolError("duplicate tool call ID")
            if response.finish_reason not in (None, "tool_calls", "tool_use"):
                raise AgentProtocolError("incomplete tool call turn")
            # Preflight the entire batch before any action. Reserve a model
            # round for consuming the tool results.
            if step == self.max_steps or count + len(ids) > self.max_tool_calls:
                raise AgentLimitError("agent execution budget exhausted", messages)
            seen.update(ids)
            for call in response.tool_calls:
                messages.append(self.registry.execute(call, ensure_config(cfg),
                    max_result_chars=self.max_result_chars))
                count += 1
        raise AgentLimitError("agent execution budget exhausted", messages)
