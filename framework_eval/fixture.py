"""Scripted wire responses exercise actual frameworks; not quality evidence."""
import json
from mini_langchain.core.messages import ToolCall

def fixture_transport(task_id):
    turn=0
    def respond(url,headers,payload,timeout):
        nonlocal turn
        turn+=1
        messages=payload["messages"]
        names=[s["function"]["name"] for s in payload.get("tools",[])]
        calls=[];answer=""
        def request(name,args):
            if name not in names:
                raise AssertionError("fixture tool not exposed")
            calls.append(ToolCall.create(f"fixture-{turn}-{len(calls)}",name,args).to_wire())
        if task_id=="t01_basic_answer":
            answer="51"
        elif task_id=="t02_structured_total":
            if turn!=1 or len(names)!=1:
                raise AssertionError("structured fixture expected one output tool")
            request(names[0],{"total":7})
        elif task_id=="t03_single_tool":
            if turn==1: request("add",{"a":2,"b":3})
            else: answer=str(json.loads(messages[-1]["content"]))
        elif task_id=="t04_multi_tool":
            if turn==1:
                request("add",{"a":2,"b":3})
                request("multiply",{"a":4,"b":5})
            else:
                answer=" and ".join(str(json.loads(m["content"])) for m in messages if m["role"]=="tool")
        elif task_id=="t05_agent_loop":
            if turn==1: request("add",{"a":2,"b":3})
            elif turn==2: request("multiply",{"a":json.loads(messages[-1]["content"]),"b":4})
            else: answer=str(json.loads(messages[-1]["content"]))
        elif task_id in ("t06_rag_citation","t07_negative_abstain"):
            if turn==1:
                request("search_knowledge",{"query":"cosine similarity vector store" if task_id.startswith("t06") else "zzzquux extraterrestrial argon"})
            elif task_id.startswith("t06"):
                records=json.loads(messages[-1]["content"])
                source=next((r["id"] for r in records if r["source"]=="retrieval"),None)
                answer=f"Cosine similarity [{source}]." if source else "INSUFFICIENT_EVIDENCE"
            else:
                answer="INSUFFICIENT_EVIDENCE"
        elif task_id=="t08_memory_second_turn":
            if turn==1: answer="OK"
            else: answer="ORCHID" if any("ORCHID" in m["content"] for m in messages if m["role"]=="user") else "UNKNOWN"
        else:
            raise ValueError("no fixture for task")
        message={"role":"assistant","content":answer}
        if calls:
            message["tool_calls"]=calls
        return {"choices":[{"message":message,"finish_reason":"tool_calls" if calls else "stop"}]}
    return respond
