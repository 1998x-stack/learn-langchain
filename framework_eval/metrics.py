"""Explicit denominators and matched-pair descriptive statistics."""
import statistics

def applicable_rate(rows,key,adapter):
    eligible=[r for r in rows if r.get("adapter")==adapter]
    return round(sum(r.get(key) is True for r in eligible)/len(eligible),4) if eligible else _rate(rows,key)

def latency_stats(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return {"n": 0}
    def pct(p):
        index = min(len(values) - 1, max(0, int(round(p * (len(values) - 1)))))
        return values[index]
    return {"n": len(values), "mean": round(statistics.fmean(values), 1),
            "median": round(statistics.median(values), 1), "min": values[0],
            "max": values[-1], "p95": pct(0.95),
            "p95_note": "unstable below 20 samples" if len(values) < 20 else None}


def aggregate(rows):
    summary = {}
    for framework in ("mini", "official"):
        scheduled = [r for r in rows if r["framework"] == framework]
        attempted = [r for r in scheduled if r.get("status") != "skipped"]
        subset = [r for r in attempted if not r.get("error_category")]
        if not scheduled:
            continue
        latencies = [ms for r in attempted for ms in r.get("model_latency_ms", [])]
        summary[framework] = {
            "scheduled": len(scheduled),
            "skipped": len(scheduled)-len(attempted),
            "attempted": len(attempted),
            "errored": len(attempted) - len(subset),
            "success_rate": round(sum(1 for r in subset if r.get("success")) / len(attempted), 4) if attempted else None,
            "exact_match_rate": round(sum(1 for r in subset if r.get("exact_match")) / len(attempted), 4) if attempted else None,
            "completion_rate": round(sum(1 for r in subset if r.get("completed")) / len(attempted), 4) if attempted else None,
            "structured_validity_rate": applicable_rate(attempted,"structured_validity","structured"),
            "citation_validity_rate": applicable_rate(attempted,"citations_valid","rag"),
            "structured_applicable":sum(r.get("adapter")=="structured" for r in attempted),
            "citation_applicable":sum(r.get("adapter")=="rag" for r in attempted),
            "model_calls": sum(r.get("model_calls", 0) for r in attempted),
            "http_requests": sum(r.get("http_requests", 0) for r in attempted),
            "failed_http_requests": sum(r.get("failed_http_requests", 0) for r in attempted),
            "tool_executions": sum(r.get("tool_executions", 0) for r in attempted),
            "input_tokens": _sum_or_none(attempted, "input_tokens"),
            "output_tokens": _sum_or_none(attempted, "output_tokens"),
            "usage_known_model_calls": sum(r.get("usage_known_model_calls", 0) for r in attempted),
            "model_latency_ms": latency_stats(latencies),
            "end_to_end_latency_ms":latency_stats([r.get("latency_ms") for r in attempted]),
        }
    return summary


def _rate(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    return round(sum(1 for v in values if v) / len(values), 4) if values else None


def _sum_or_none(rows, key):
    values = [r.get(key) for r in rows]
    if not values or any(v is None for v in values):
        return None
    return sum(values)


def tool_accuracy(rows, tasks):
    """Correct tool selection and argument accuracy, with an explicit denominator."""
    expected_by_id = {t["task_id"]: t for t in tasks}
    out = {}
    for framework in ("mini", "official"):
        rows_f = [r for r in rows if r["framework"] == framework and r.get("status") != "skipped"]
        with_tools = [r for r in rows_f if expected_by_id[r["task_id"]]["expected_tool_names"]]
        selection = 0
        arguments = 0
        argument_tasks = 0
        for row in with_tools:
            task = expected_by_id[row["task_id"]]
            wanted = set(task["expected_tool_names"])
            got = set(row.get("tool_requests", []))
            if wanted == got and not row.get("error_category"):
                selection += 1
            if task.get("expected_tool_arguments"):
                argument_tasks += 1
                if row.get("tool_arguments_ok") and not row.get("error_category"):
                    arguments += 1
        out[framework] = {
            "tasks_with_expected_tools": len(with_tools),
            "correct_tool_selection_rate": round(selection / len(with_tools), 4) if with_tools else None,
            "tasks_with_labeled_arguments": argument_tasks,
            "tool_argument_accuracy": round(arguments / argument_tasks, 4) if argument_tasks else None,
            "exact_argument_accuracy":sum(bool(r.get("tool_arguments_exact")) for r in with_tools if expected_by_id[r["task_id"]].get("expected_tool_arguments"))/argument_tasks if argument_tasks else None,
        }
    return out

def paired_summary(rows,plan):
    groups={}
    for p in plan:
        groups.setdefault((p["task_id"],p["repetition"]),set()).add(p["framework"])
    expected={key for key,fs in groups.items() if fs=={"mini","official"}}
    found={}
    for r in rows:
        key=(r["task_id"],r["repetition"])
        if key in expected:
            slot=found.setdefault(key,{})
            if r["framework"] in slot:
                raise ValueError("duplicate paired trial")
            slot[r["framework"]]=r
    counts={"both_pass":0,"mini_only":0,"official_only":0,"both_fail":0}
    latency=[];tokens=[]
    for key in expected:
        pair=found.get(key,{})
        if set(pair)!={"mini","official"} or any(r["status"]=="skipped" for r in pair.values()):
            continue
        a,b=pair["mini"],pair["official"]
        x,y=a["status"]=="passed",b["status"]=="passed"
        counts["both_pass" if x and y else "mini_only" if x else "official_only" if y else "both_fail"]+=1
        if all(type(r.get("latency_ms")) in (float,int) for r in (a,b)):
            latency.append(a["latency_ms"]-b["latency_ms"])
        if all(type(r.get(k)) is int for r in (a,b) for k in ("input_tokens","output_tokens")):
            tokens.append(a["input_tokens"]+a["output_tokens"]-b["input_tokens"]-b["output_tokens"])
    n=sum(counts.values())
    return {"scheduled_pairs":len(expected),"attempted_pairs":n,"incomplete_pairs":len(expected)-n,**counts,
            "paired_success_difference":(counts["mini_only"]-counts["official_only"])/n if n else None,
            "latency_delta_mini_minus_official_ms":{"n":len(latency),"median":statistics.median(latency) if latency else None},
            "token_delta_mini_minus_official":{"n":len(tokens),"median":statistics.median(tokens) if tokens else None},
            "interpretation":"descriptive only; repeated tasks are not independent samples"}
