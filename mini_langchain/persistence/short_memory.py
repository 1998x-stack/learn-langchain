"""Trim model context without deleting durable conversation history."""
from dataclasses import dataclass
import json
from mini_langchain.core.messages import SystemMessage,HumanMessage,to_wire
from mini_langchain.agents.loop import validate_history

class ContextBudgetError(ValueError):
    pass

def estimated_tokens(messages):
    """Rough byte-based estimate, not a provider tokenizer or hard token limit."""
    payload=json.dumps([to_wire(m) for m in messages],ensure_ascii=False,separators=(",",":"))
    return (len(payload.encode("utf-8"))+3)//4 + 4*len(messages)

@dataclass(frozen=True)
class ContextWindow:
    messages: tuple
    dropped: tuple
    estimated_cost: int

def trim_history(messages,budget,*,counter=estimated_tokens):
    if type(budget) is not int or budget<1:
        raise ValueError("positive context budget required")
    messages=list(messages)
    validate_history(messages)
    leading=[]
    while messages and isinstance(messages[0],SystemMessage):
        leading.append(messages.pop(0))
    turns=[]
    for message in messages:
        if isinstance(message,HumanMessage):
            turns.append([message])
        elif isinstance(message,SystemMessage) or not turns:
            raise ValueError("expected leading system messages and user-started turns")
        else:
            turns[-1].append(message)
    if not turns:
        raise ValueError("expected at least one user turn")
    retained=list(leading)+turns[-1]
    if counter(retained)>budget:
        raise ContextBudgetError("system plus newest complete turn exceeds budget")
    first=len(turns)-1
    for i in range(first-1,-1,-1):
        candidate=list(leading)+[m for group in turns[i:] for m in group]
        if counter(candidate)>budget:
            break
        retained,first=candidate,i
    dropped=[m for group in turns[:first] for m in group]
    validate_history(retained)
    return ContextWindow(tuple(retained),tuple(dropped),counter(retained))

def extractive_summary(dropped,*,max_chars=300):
    """Explicit lossy preview for inspection, not an instruction or model summary."""
    if type(max_chars) is not int or max_chars<1:
        raise ValueError("positive max_chars required")
    text="\n".join(f"{m.role}: {m.content}" for m in dropped)
    return text[:max_chars]

class ThreadChat:
    """Store full transcript in checkpointed graph state, trim only model input."""
    def __init__(self,model,saver,*,graph_revision="thread-chat-v1",budget=512,counter=estimated_tokens):
        from typing import TypedDict
        from mini_langchain.graph import StateGraph, START, END
        from mini_langchain.core.messages import AIMessage
        from .sqlite import DurableGraph
        class State(TypedDict):
            messages:list
        def respond(state,config):
            window=trim_history(state["messages"],budget,counter=counter)
            answer=model.invoke(list(window.messages),config)
            if (not isinstance(answer,AIMessage) or answer.tool_calls or
                    answer.finish_reason not in (None,"stop","end_turn")):
                raise ValueError("ThreadChat only accepts final text responses")
            return {"messages":state["messages"]+[answer]}
        graph=StateGraph(State).add_node("respond",respond).add_edge(START,"respond").add_edge("respond",END).compile()
        self.runtime=DurableGraph(graph,saver,graph_revision=graph_revision)
        self.saver=saver

    def begin_turn(self,thread_id,text,config=None):
        from .sqlite import CheckpointConflict
        prior=self.saver.get(thread_id)
        if prior is not None and prior.frame.pending:
            raise CheckpointConflict("resume the unfinished turn first")
        history=[] if prior is None else prior.frame.state["messages"]
        return self.runtime.start(thread_id,{"messages":history+[HumanMessage(text)]},config,
            expected_version=None if prior is None else prior.version)

    def invoke(self,thread_id,text,config=None):
        self.begin_turn(thread_id,text,config)
        return self.runtime.resume(thread_id,config).frame.state["messages"][-1]
