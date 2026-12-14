"""S09's protocol and budgets expressed as a compiled state graph."""
from typing import TypedDict, Annotated
import operator
from mini_langchain.core.messages import AIMessage, BaseMessage, normalize_input
from mini_langchain.core.tools import ToolRegistry
from mini_langchain.core.runnable import Runnable, ensure_config
from mini_langchain.graph import StateGraph, START, END
from .loop import AgentResult, AgentProtocolError, AgentLimitError, validate_history

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage],operator.add]
    model_calls: int
    tool_calls: int

class GraphAgent(Runnable):
    def __init__(self,model,tools,*,max_steps=10,max_tool_calls=20,max_result_chars=12000):
        for n in (max_steps,max_tool_calls,max_result_chars):
            if type(n) is not int or n < 1:
                raise ValueError("limits must be positive integers")
        self.max_steps = max_steps
        registry = ToolRegistry(tools)
        bound = model.bind_tools(list(registry.tools.values()))

        def model_node(state,config):
            messages = state["messages"]
            seen = validate_history(messages)
            response = bound.invoke(messages,config)
            if not isinstance(response,AIMessage):
                raise AgentProtocolError("expected AIMessage")
            step = state["model_calls"]+1
            if not response.tool_calls:
                if response.finish_reason not in (None,"stop","end_turn"):
                    raise AgentProtocolError("model did not finish normally")
            else:
                ids = [c.id for c in response.tool_calls]
                if len(ids)!=len(set(ids)) or seen.intersection(ids):
                    raise AgentProtocolError("duplicate tool call ID")
                if response.finish_reason not in (None,"tool_calls","tool_use"):
                    raise AgentProtocolError("incomplete tool call turn")
                if step>=max_steps or state["tool_calls"]+len(ids)>max_tool_calls:
                    raise AgentLimitError("agent execution budget exhausted",messages+[response])
            return {"messages":[response],"model_calls":step}

        def tools_node(state,config):
            calls = state["messages"][-1].tool_calls
            return {"messages":[registry.execute(call,config,max_result_chars=max_result_chars)
                                for call in calls],
                    "tool_calls":state["tool_calls"]+len(calls)}

        builder = StateGraph(AgentState)
        builder.add_node("model",model_node)
        builder.add_node("tools",tools_node)
        builder.add_edge(START,"model")
        builder.add_conditional_edges("model",lambda s: "tools" if s["messages"][-1].tool_calls else END)
        builder.add_edge("tools","model")
        self.graph = builder.compile()

    def initial_state(self,input):
        messages = normalize_input(input)
        validate_history(messages)
        return {"messages":messages,"model_calls":0,"tool_calls":0}

    def invoke(self,input,config=None):
        cfg = ensure_config(config)
        cfg.setdefault("recursion_limit",2*self.max_steps-1)
        state = self.graph.invoke(self.initial_state(input),cfg)
        return AgentResult(tuple(state["messages"]),state["model_calls"],state["tool_calls"])
