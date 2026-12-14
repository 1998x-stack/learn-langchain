"""Evaluation orchestration; explicit fixture, live and offline rescoring modes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import uuid
from . import SCORING_VERSION,OBSERVATION_VERSION
from .dataset import ROOT,TASKS_FILE,load_dataset,trial_plan
from .adapters import RUNNERS
from .meter import Meter,RequestBudget
from .fixture import fixture_transport
from .scoring import score
from .metrics import aggregate,tool_accuracy,paired_summary
from .journal import AppendLog,Journal,write_json,read_rows
from mini_langchain.models.config import provider_settings
from mini_langchain.models.openai import OpenAIChatModel
from mini_langchain.models.transport import ProviderError

def bounded_observation(raw,meter,secrets=()):
    obs={**raw,"tool_evidence":meter.evidence()}
    answer=obs.get("answer")
    if isinstance(answer,str) and len(answer)>8192:
        obs["answer"]=answer[:8192]
        obs["truncated"]=True
    changed=False
    def redact(value):
        nonlocal changed
        if isinstance(value,str):
            for key in secrets:
                if key and key in value:
                    value=value.replace(key,"[REDACTED]")
                    changed=True
            return value
        if isinstance(value,list):
            return [redact(v) for v in value]
        if isinstance(value,dict):
            return {k:redact(v) for k,v in value.items()}
        return value
    obs=redact(obs)
    if changed:
        obs["redacted"]=True
    return obs

def summarize(rows,tasks,plan):
    return {"summary":aggregate(rows),"tool_accuracy":tool_accuracy(rows,tasks),
            "paired":paired_summary(rows,plan),"scheduled_trials":len(plan),"recorded_trials":len(rows),
            "missing_trials":len(plan)-len(rows)}

def execute(tasks,plan,*,mode,budget,run_id,row_log,journal,runners=RUNNERS,secrets=()):
    if mode not in ("fixture","live"):
        raise ValueError("invalid execution mode")
    by_id={t["task_id"]:t for t in tasks}
    rows=[]
    auth_blocked=False
    for trial in plan:
        task=by_id[trial["task_id"]]
        tid=trial["trial_id"]
        emit=lambda kind,**fields:journal.emit(tid,kind,**fields)
        emit("trial_started")
        base={**trial,"run_id":run_id,"mode":mode,"scoring_version":SCORING_VERSION,
              "observation_version":OBSERVATION_VERSION,"category":task["category"],"adapter":task["adapter"]}
        if auth_blocked or budget.used>=budget.limit:
            row={**base,"status":"skipped","reason":"authentication failed" if auth_blocked else "transport budget exhausted"}
        else:
            meter=Meter(tid,budget=budget,request_limit=task["maximum_steps"],emit=emit,
                        transport=fixture_transport(task["task_id"]) if mode=="fixture" else None)
            start=time.perf_counter()
            try:
                raw=runners[trial["framework"]](task,meter)
                observation=bounded_observation(raw,meter,secrets)
                scored=score(task,observation)
                row={**base,"observation":observation,**scored,
                     "status":"passed" if scored["success"] else "failed"}
            except ProviderError as exc:
                if exc.status in (401,403):
                    auth_blocked=True
                row={**base,"status":"error","error_category":"provider_error","provider_status":exc.status}
            except Exception as exc:
                row={**base,"status":"error","error_category":type(exc).__name__}
            row.update(meter.as_dict())
            row["transport_requests"]=meter.http_requests
            row["network_requests"]=meter.http_requests if mode=="live" else 0
            row["latency_ms"]=int((time.perf_counter()-start)*1000)
            row["tool_requests"]=bounded_observation({},meter,secrets)["tool_evidence"]["tool_requests"]
        row_log.append(row)
        emit("trial_finished",status=row["status"])
        rows.append(row)
        print(f'{tid} {row["status"]} requests={row.get("transport_requests",0)}',flush=True)
    return rows

def replay(path,dataset):
    path=Path(path)
    manifest=json.loads(path.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if manifest.get("dataset_sha256")!=dataset.sha256 or manifest.get("observation_version")!=OBSERVATION_VERSION:
        raise ValueError("dataset or observation format mismatch")
    plan=manifest["plan"]
    planned={p["trial_id"]:p for p in plan}
    if len(planned)!=len(plan):
        raise ValueError("duplicate trial in manifest")
    tasks={t["task_id"]:t for t in dataset.tasks}
    rows=[];seen=set()
    for row in read_rows(path):
        tid=row.get("trial_id")
        if (tid not in planned or tid in seen or row.get("run_id")!=manifest["run_id"]
                or row.get("mode")!=manifest["mode"] or row.get("observation_version")!=OBSERVATION_VERSION
                or any(row.get(k)!=v for k,v in planned[tid].items())):
            raise ValueError("unexpected or duplicate recorded trial")
        seen.add(tid)
        if row["status"] in ("passed","failed"):
            row={**row,**score(tasks[row["task_id"]],row["observation"])}
            row["status"]="passed" if row["success"] else "failed"
        elif row["status"] not in ("error","skipped"):
            raise ValueError("invalid trial status")
        rows.append(row)
    return {"mode":"replay","source_mode":manifest["mode"],"source_run_id":manifest["run_id"],
            "scoring_version":SCORING_VERSION,"dataset_sha256":dataset.sha256,
            **summarize(rows,dataset.tasks,plan)}

def _commit():
    proc=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True,check=False)
    return proc.stdout.strip() if proc.returncode==0 else None

def main(argv=None):
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live",action="store_true")
    mode.add_argument("--fixture",action="store_true")
    mode.add_argument("--replay",type=Path)
    p.add_argument("--dataset",type=Path,default=TASKS_FILE)
    p.add_argument("--repetitions",type=int,default=2)
    p.add_argument("--out",default="experiments/framework_evaluation/results/paired.jsonl")
    p.add_argument("--max-requests","--max-model-calls",dest="max_requests",type=int,default=120)
    p.add_argument("--only-tasks",default="")
    p.add_argument("--frameworks",choices=("both","mini","official"),default="both")
    p.add_argument("--replay-out",type=Path)
    args=p.parse_args(argv)
    dataset=load_dataset(args.dataset)
    if args.replay:
        report=replay(args.replay,dataset)
        if args.replay_out:
            write_json(args.replay_out,report)
        print(json.dumps(report,indent=2))
        return int(report["missing_trials"]>0)
    selected={v.strip() for v in args.only_tasks.split(",") if v.strip()}
    if selected-{t["task_id"] for t in dataset.tasks}:
        p.error("unknown task ID")
    tasks=tuple(t for t in dataset.tasks if not selected or t["task_id"] in selected)
    frameworks=("mini","official") if args.frameworks=="both" else (args.frameworks,)
    plan=trial_plan(tasks,args.repetitions,frameworks)
    budget=RequestBudget(args.max_requests)
    secrets=()
    run_mode="live" if args.live else "fixture"
    if args.live:
        settings=provider_settings()
        if settings["adapter"] is not OpenAIChatModel:
            p.error("comparison requires OpenAI-compatible provider")
        secrets=tuple(os.environ[n] for n in settings["api_key_env"] if n and os.getenv(n))
        if not secrets or secrets[0]=="your_api_key_here":
            p.error("selected provider credential missing")
        provider=settings["provider"];model=settings["model"]
    else:
        provider=model="fixture"
    run_id=uuid.uuid4().hex
    out=Path(args.out)
    if not out.is_absolute():
        out=ROOT/out
    out.parent.mkdir(parents=True,exist_ok=True)
    out=out.with_name(f"{out.stem}-{run_id}{out.suffix or '.jsonl'}")
    manifest={"run_id":run_id,"mode":run_mode,"provider":provider,"model":model,
              "dataset_version":dataset.version,"dataset_sha256":dataset.sha256,"commit_sha":_commit(),
              "scoring_version":SCORING_VERSION,"observation_version":OBSERVATION_VERSION,
              "transport_budget":budget.limit,"plan":plan,
              "limitations":["tool schemas and memory backends differ","provider sampling uncontrolled",
                             "fixture responses scripted","journal fsync affects measured local latency"]}
    write_json(out.with_suffix(".manifest.json"),manifest)
    with AppendLog(out) as row_log,AppendLog(out.with_suffix(".events.jsonl")) as event_log:
        rows=execute(tasks,plan,mode=run_mode,budget=budget,run_id=run_id,row_log=row_log,
                     journal=Journal(event_log,run_id),secrets=secrets)
    report={**manifest,"transport_requests_used":budget.used,"network_requests_used":budget.used if args.live else 0,
            **summarize(rows,tasks,plan)}
    # Preserve the earlier independent graph/approval parity evidence.
    # Do not make provider calls or include these checks in task-success rates.
    if args.frameworks=="both":
        from .local_checks import deterministic_mini,deterministic_official,deterministic_approval
        report["deterministic_local"]={}
        for name,check in (("graph_mini",deterministic_mini),("graph_official",deterministic_official),("approval",deterministic_approval)):
            try:
                report["deterministic_local"][name]=check()
            except Exception as exc:
                report["deterministic_local"][name]={"error":type(exc).__name__}
    local=report.get("deterministic_local",{})
    if "graph_mini" in local and "graph_official" in local:
        if any(local[k].get("final_total")!=29 or local[k].get("node_tasks")!=4 for k in ("graph_mini","graph_official")):
            local["graph_contract"]={"error":"GraphParityInvariant"}
    write_json(out.with_suffix(".report.json"),report)
    print(json.dumps({k:report[k] for k in ("mode","summary","paired","transport_requests_used")},indent=2))
    print(f"rows: {out}")
    local_error=any("error" in v for v in report.get("deterministic_local",{}).values())
    return int(local_error or any(r["status"] in ("error","skipped") or (not args.live and r["status"]!="passed") for r in rows))
