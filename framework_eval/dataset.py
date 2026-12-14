"""Validate the hand-labelled synthetic dataset and fingerprint its exact bytes."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import re

ROOT=Path(__file__).resolve().parents[1]
TASKS_FILE=ROOT/"datasets/framework_evaluation/tasks.json"
FRAMEWORKS={"mini","official"}
PROMPTS={"concise_numeric","structured_json","tool_user","rag_cited"}
CATEGORIES={"direct":{"basic_llm"},"structured":{"structured_output"},
            "agent":{"single_tool","multi_tool","agent_loop"},
            "rag":{"rag","negative"},"memory":{"memory"}}

@dataclass(frozen=True)
class Dataset:
    version:str
    sha256:str
    tasks:tuple

def _strings(value):
    return isinstance(value,list) and all(isinstance(v,str) and v for v in value) and len(set(value))==len(value)

def load_dataset(path=TASKS_FILE):
    raw=Path(path).read_bytes()
    data=json.loads(raw)
    if not isinstance(data,dict) or not isinstance(data.get("dataset_version"),str) or not isinstance(data.get("tasks"),list):
        raise ValueError("invalid dataset envelope")
    seen=set()
    for task in data["tasks"]:
        if not isinstance(task,dict):
            raise ValueError("task must be an object")
        tid=task.get("task_id")
        if not isinstance(tid,str) or not re.fullmatch(r"[a-zA-Z0-9_-]+",tid) or tid in seen:
            raise ValueError("invalid or duplicate task ID")
        seen.add(tid)
        kind=task.get("adapter")
        if kind not in CATEGORIES or task.get("category") not in CATEGORIES[kind] or task.get("system_prompt_id") not in PROMPTS:
            raise ValueError("unknown adapter/category/prompt")
        if type(task.get("maximum_steps")) is not int or not 1<=task["maximum_steps"]<=20:
            raise ValueError("invalid task step budget")
        if any(not isinstance(task.get(k),str) or not task[k] for k in ("user_input","expected_answer","success_criteria")):
            raise ValueError("missing task input or label")
        for key in ("expected_tool_names","expected_evidence_ids","applicable_frameworks","required_capabilities"):
            if not _strings(task.get(key)):
                raise ValueError("invalid list field: "+key)
        if not task["applicable_frameworks"] or not set(task["applicable_frameworks"])<=FRAMEWORKS:
            raise ValueError("unknown or empty framework")
        args=task.get("expected_tool_arguments")
        if not isinstance(args,dict) or not set(args)<=set(task["expected_tool_names"]) or any(
                not isinstance(v,dict) or any(type(n) not in (int,str,bool) for n in v.values()) for v in args.values()):
            raise ValueError("invalid argument labels")
        if kind=="memory" and any(not isinstance(task.get(k),str) or not task[k] for k in ("thread_id","turn_one")):
            raise ValueError("missing memory turn")
        if kind in ("direct","structured","agent"):
            nums=task.get("expected_numbers",[task["expected_answer"]])
            if not isinstance(nums,list) or not nums or any(not isinstance(n,str) or not re.fullmatch(r"-?\d+",n) for n in nums):
                raise ValueError("invalid numeric labels")
            if task["category"]=="multi_tool" and len(nums)<2:
                raise ValueError("missing multi-tool result labels")
        behavior=task.get("expected_behavior")
        if behavior not in ("answer","abstain") or (behavior=="abstain" and (kind!="rag" or task["expected_answer"]!="INSUFFICIENT_EVIDENCE")):
            raise ValueError("invalid abstention contract")
        if kind=="rag" and behavior=="answer" and not task["expected_evidence_ids"]:
            raise ValueError("missing relevant source labels")
    if not seen:
        raise ValueError("empty dataset")
    return Dataset(data["dataset_version"],sha256(raw).hexdigest(),tuple(data["tasks"]))

def trial_plan(tasks,repetitions,frameworks=("mini","official")):
    if type(repetitions) is not int or not 1<=repetitions<=100:
        raise ValueError("invalid repetitions")
    if not frameworks or not set(frameworks)<=FRAMEWORKS:
        raise ValueError("invalid frameworks")
    plan=[]
    for rep in range(repetitions):
        for i,t in enumerate(tasks):
            order=[f for f in ("mini","official") if f in frameworks and f in t["applicable_frameworks"]]
            if (rep+i)%2:
                order.reverse()
            for pos,framework in enumerate(order):
                plan.append({"trial_id":f'{rep}:{t["task_id"]}:{framework}',"task_id":t["task_id"],
                             "framework":framework,"repetition":rep,"position":pos})
    if not plan:
        raise ValueError("empty trial plan")
    return plan
