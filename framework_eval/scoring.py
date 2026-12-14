"""Pure scoring, independent of model and execution adapter."""
import re
from collections import Counter
from types import SimpleNamespace
from mini_langchain.retrieval.rag import check_citations

def normalize(text):
    return re.sub(r"[^a-z0-9.\-]+"," ",(text or "").casefold()).strip()

def evaluate_answer(task,answer,meter=None):
    if not isinstance(answer,str):
        return {"exact_match":False,"answer_contains_expected":False,"success":False}
    expected=task["expected_answer"]
    norm=normalize(answer)
    exact=norm==normalize(expected)
    contains=bool(re.search(r"(?<![a-z0-9])"+re.escape(normalize(expected))+r"(?![a-z0-9])",norm))
    kind=task["adapter"]
    if kind=="rag":
        clean=re.sub(r"\[[^\[\]\n]+\]","",answer).casefold()
        success=contains and not re.search(r"\b(?:not|never|instead of|rather than)\s+(?:the\s+)?"+re.escape(expected.casefold())+r"\b",clean)
    elif kind=="memory":
        success=exact
    elif task["category"]=="multi_tool":
        clean=re.sub(r"\b(?:add|multiply|and)\b"," ",answer.casefold())
        clean=re.sub(r"[:=,;\s\[\]()]+"," ",clean).strip()
        success=Counter(clean.split())==Counter(task["expected_numbers"])
    else:
        success=bool(re.fullmatch(r"\s*"+re.escape(expected)+r"\s*",answer))
    return {"answer":answer[:400],"exact_match":exact,"answer_contains_expected":contains,"success":success}

def rag_success(task,answer,citations,valid,evidence):
    if task["expected_behavior"]=="abstain":
        return valid and answer.strip()=="INSUFFICIENT_EVIDENCE" and not citations
    sources={evidence[c].get("source") or c.split("#",1)[0] for c in citations if c in evidence}
    return valid and evaluate_answer(task,answer)["success"] and set(task["expected_evidence_ids"])<=sources

def _matches(name,actual,expected,commutative):
    if not isinstance(actual,dict) or set(actual)!=set(expected):
        return False
    same=lambda a,b:type(a) is type(b) and a==b
    if all(same(actual[k],v) for k,v in expected.items()):
        return True
    return (commutative and name in ("add","multiply") and set(expected)=={"a","b"}
            and same(actual["a"],expected["b"]) and same(actual["b"],expected["a"]))

def _arguments_ok(task,meter,*,commutative=True):
    wanted=task.get("expected_tool_arguments") or {}
    if not wanted:
        return None
    return all(any(e["name"]==name and _matches(name,e["args"],expected,commutative)
                   for e in meter.tool_arguments) for name,expected in wanted.items())

def agent_success(task,meter):
    wanted=set(task["expected_tool_names"])
    if (wanted!=set(meter.tool_requests) or not wanted<={e["name"] for e in meter.tool_arguments}
            or getattr(meter,"tool_errors",0)):
        return False
    if task.get("expected_tool_arguments") and not _arguments_ok(task,meter):
        return False
    if task["category"]=="single_tool":
        return meter.tool_executions==1
    if task["category"]=="multi_tool":
        return meter.tool_executions==2 and any(set(b)==wanted and len(b)==2 for b in meter.tool_batches)
    if task["category"]=="agent_loop":
        return [b for b in meter.tool_batches if b]==[["add"],["multiply"]] and meter.tool_executions==2
    return True

def score(task,observation):
    meter=SimpleNamespace(**observation["tool_evidence"])
    completed=observation.get("completed") is True
    result={"completed":completed,"success":False,"exact_match":None,
            "structured_validity":None,"citations_valid":None,"citations":[],
            "tool_arguments_ok":_arguments_ok(task,meter),
            "tool_arguments_exact":_arguments_ok(task,meter,commutative=False)}
    if not completed or observation.get("redacted") or observation.get("truncated"):
        return result
    kind=task["adapter"]
    if kind=="structured":
        response=observation.get("structured_response")
        valid=isinstance(response,dict) and set(response)=={"total"} and type(response["total"]) is int
        result.update(structured_validity=valid,success=valid and response["total"]==int(task["expected_answer"]))
        return result
    answer=observation.get("answer","")
    result.update(evaluate_answer(task,answer))
    if kind=="rag":
        evidence={e["id"]:e for e in observation.get("evidence",[])}
        citations,valid=check_citations(answer,list(evidence.values()))
        result.update(citations=list(citations),citations_valid=valid,
                      success=rag_success(task,answer,citations,valid,evidence))
    if kind in ("agent","rag"):
        result["success"]=bool(result["success"] and agent_success(task,meter))
    return result
