"""Versioned, allowlisted JSON serialization, never pickle or dynamic imports."""
import json
import math
from mini_langchain.core.messages import (
    HumanMessage, SystemMessage, AIMessage, ToolMessage, ToolCall, Usage
)
from mini_langchain.graph.pregel import RunFrame, Task

def encode(value):
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("dictionary keys must be strings")
        # Encode maps as tagged pairs, so user data cannot impersonate a type tag.
        return {"t":"dict","v":[[k,encode(v)] for k,v in value.items()]}
    if type(value) in (list, tuple):
        return {"t":"list" if type(value) is list else "tuple","v":[encode(v) for v in value]}
    if type(value) in (HumanMessage,SystemMessage,AIMessage,ToolMessage):
        fields = {"content":value.content,"id":value.id}
        if isinstance(value,AIMessage):
            fields.update(usage=None if value.usage is None else
                          [value.usage.input_tokens,value.usage.output_tokens],
                          finish_reason=value.finish_reason,
                          tool_calls=[c.to_wire() for c in value.tool_calls])
        if isinstance(value,ToolMessage):
            fields.update(tool_call_id=value.tool_call_id,status=value.status)
        return {"t":value.role,"v":encode(fields)}
    raise TypeError("unsupported checkpoint value: "+type(value).__name__)

def decode(value):
    if value is None or type(value) in (str,bool,int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if not isinstance(value,dict) or set(value)!={"t","v"}:
        raise ValueError("invalid encoded value")
    tag, body = value["t"],value["v"]
    if tag=="dict":
        result={}
        for key,item in body:
            if type(key) is not str or key in result:
                raise ValueError("invalid or duplicate mapping key")
            result[key]=decode(item)
        return result
    if tag in ("list","tuple"):
        items=[decode(v) for v in body]
        return items if tag=="list" else tuple(items)
    if tag in ("user","system","assistant","tool"):
        fields=decode(body)
        if tag=="assistant":
            usage=fields["usage"]
            return AIMessage(fields["content"],None if usage is None else Usage(*usage),
                fields["finish_reason"],tuple(ToolCall.from_wire(c) for c in fields["tool_calls"]),
                id=fields["id"])
        if tag=="tool":
            return ToolMessage(fields["content"],fields["tool_call_id"],fields["status"],id=fields["id"])
        cls=HumanMessage if tag=="user" else SystemMessage
        return cls(fields["content"],id=fields["id"])
    raise ValueError("unsupported checkpoint tag")

def dumps_frame(frame):
    return json.dumps({"format":1,"state":encode(frame.state),
        "pending":[{"node":t.node,"arg":encode(t.arg)} for t in frame.pending],
        "arrivals":[sorted(a) for a in frame.arrivals],"step":frame.step},
        ensure_ascii=False,allow_nan=False,separators=(",",":"))

def loads_frame(payload):
    data=json.loads(payload)
    if data["format"]!=1 or type(data["step"]) is not int or data["step"]<0:
        raise ValueError("unsupported checkpoint format or step")
    state=decode(data["state"])
    pending=tuple(Task(t["node"],decode(t["arg"])) for t in data["pending"])
    if not isinstance(state,dict) or any(not isinstance(t.node,str) or
        (t.arg is not None and not isinstance(t.arg,dict)) for t in pending):
        raise ValueError("invalid checkpoint frame")
    if any(not isinstance(a,list) or any(not isinstance(n,str) for n in a)
           for a in data["arrivals"]):
        raise ValueError("invalid join arrivals")
    return RunFrame(state,pending,tuple(frozenset(a) for a in data["arrivals"]),data["step"])
