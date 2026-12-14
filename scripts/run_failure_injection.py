"""Crash-injection matrix with real process termination (``os._exit``).

Every scenario runs the durable runtime in a child process that is killed at a
named boundary, then reopens the databases in the parent and records what was
committed, what replayed and how many effects happened.

No network, no real external side effect: the only effect is an atomic counter
in a temporary SQLite file with an idempotency receipt.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mini_langchain.agents import create_agent  # noqa: E402
from mini_langchain.core.messages import AIMessage, ToolCall, ToolMessage  # noqa: E402
from mini_langchain.core.tools import tool  # noqa: E402
from mini_langchain.graph import END, START, StateGraph  # noqa: E402
from mini_langchain.models.fake import FakeChatModel  # noqa: E402
from mini_langchain.persistence import SQLiteSaver, SQLiteStore  # noqa: E402
from mini_langchain.persistence.effects import IdempotentCounter  # noqa: E402
from mini_langchain.persistence.sqlite import CheckpointConflict, DurableGraph  # noqa: E402

CRASH_EXIT = 71
SCENARIOS = (
    "before_model",
    "after_model_before_commit",
    "after_checkpoint_commit",
    "before_tool",
    "effect_before_checkpoint",
    "approval_before_tool",
    "memory_before_completion",
)


class State(TypedDict):
    operation_id: str
    delta: int
    total: int


def _witness(path):
    with Path(path).open("a",encoding="utf-8") as out:
        out.write("completed\n")
        out.flush()
        os.fsync(out.fileno())

def _witness_count(path):
    path=Path(path)
    return len(path.read_text(encoding="utf-8").splitlines()) if path.exists() else 0

def _counter_graph(checkpoint, effects, crash_at=None):
    counter = IdempotentCounter(effects)

    def call_model(state):
        if crash_at == "before_model":
            os._exit(CRASH_EXIT)
        # A real local fixture model invocation, never network inference.
        reply=FakeChatModel([AIMessage("ready")]).invoke("prepare")
        if reply.content!="ready":
            raise AssertionError("fixture response mismatch")
        _witness(Path(checkpoint).parent/"model-attempts.log")
        if crash_at == "after_model_before_commit":
            os._exit(CRASH_EXIT)
        return {}

    def apply(state):
        if crash_at == "before_tool":
            os._exit(CRASH_EXIT)
        total = counter.apply(state["operation_id"], state["delta"])
        if crash_at == "effect_before_checkpoint":
            os._exit(CRASH_EXIT)
        return {"total": total}

    graph = (StateGraph(State)
             .add_node("model", call_model)
             .add_node("apply", apply)
             .add_edge(START, "model")
             .add_edge("model", "apply")
             .add_edge("apply", END)
             .compile())
    return DurableGraph(graph, SQLiteSaver(checkpoint), graph_revision="inject-v1"), counter


def run_counter_scenario(root, crash_at):
    checkpoint = Path(root) / "checkpoint.sqlite"
    effects = Path(root) / "effects.sqlite"
    runtime, _ = _counter_graph(checkpoint, effects, crash_at)
    runtime.start("t", {"operation_id": "op-1", "delta": 7, "total": 0})

    child = subprocess.run(
        [sys.executable, __file__, "--worker", "counter", str(checkpoint), str(effects), crash_at],
        timeout=60, check=False, capture_output=True, text=True)
    before = SQLiteSaver(checkpoint).get("t")
    counter = IdempotentCounter(effects)
    effect_after_crash = counter.value()
    witness=checkpoint.parent/"model-attempts.log"
    model_attempts_before=_witness_count(witness)
    runtime, counter = _counter_graph(checkpoint, effects)
    resumed = runtime.resume("t")
    return {
        "crash_exit": child.returncode,
        "checkpoint_version_after_crash": None if before is None else before.version,
        "pending_after_crash": [] if before is None else [t.node for t in before.frame.pending],
        "effect_after_crash": effect_after_crash,
        "final_version": resumed.version,
        "final_total": resumed.frame.state["total"],
        "effect_after_resume": counter.value(),
        "expected_effects": 7,
        "duplicate_effects": max(0, counter.value() - 7),
        "receipt_count": counter.receipt_count(),
        "worker_traceback": "Traceback" in (child.stderr or ""),
        "model_attempts_after_crash":model_attempts_before,
        "model_attempts_after_resume":_witness_count(witness),
    }


def run_checkpoint_scenario(root):
    """The child itself commits the model barrier, then dies."""
    checkpoint=Path(root)/"checkpoint.sqlite"
    effects=Path(root)/"effects.sqlite"
    witness=Path(root)/"model-attempts.log"
    runtime,_=_counter_graph(checkpoint,effects)
    runtime.start("t",{"operation_id":"op-1","delta":7,"total":0})
    child=subprocess.run([sys.executable,__file__,"--worker","checkpoint",
                          str(checkpoint),str(effects)],timeout=60,check=False,capture_output=True,text=True)
    runtime,counter=_counter_graph(checkpoint,effects)
    before=runtime.inspect("t")
    attempts_before=_witness_count(witness)
    effect_before=counter.value()
    resumed=runtime.resume("t")
    attempts_after=_witness_count(witness)
    return {"crash_exit":child.returncode,"checkpoint_version_after_crash":before.checkpoint.version,
            "pending_after_crash":[t.node for t in before.checkpoint.frame.pending],
            "effect_after_crash":effect_before,"final_version":resumed.version,
            "final_total":resumed.frame.state["total"],"effect_after_resume":counter.value(),
            "expected_effects":7,"duplicate_effects":max(0,counter.value()-7),
            "receipt_count":counter.receipt_count(),
            "model_attempts_after_crash":attempts_before,"model_attempts_after_resume":attempts_after,
            "resume_replayed_a_committed_step":attempts_after!=attempts_before,
            "worker_traceback":"Traceback" in (child.stderr or "")}


def _note_tool(counter):
    @tool
    def save_note(text: str) -> str:
        """Save an approved note."""
        return str(counter.apply("note-1", 1))

    return save_note


def run_agent_scenario(root, crash_at):
    """Crash at a model / approval boundary inside the durable agent harness."""
    checkpoint = Path(root) / "agent.sqlite"
    store_path = Path(root) / "memory.sqlite"
    effects_file = Path(root) / "effects.sqlite"
    counter = IdempotentCounter(str(effects_file))

    child = subprocess.run(
        [sys.executable, __file__, "--worker", "agent-crash", str(checkpoint),
         str(store_path), str(effects_file), crash_at],
        timeout=60, check=False, capture_output=True, text=True)
    reopened = SQLiteSaver(checkpoint).get("t")
    effect_after_crash = counter.value()

    agent = create_agent(FakeChatModel([AIMessage("done")]), [_note_tool(counter)],
                         checkpointer=SQLiteSaver(checkpoint),
                         approval_tools=["save_note"], store=SQLiteStore(store_path))
    expected = 1 if crash_at == "approval_before_tool" else 0
    try:
        finished = agent.resume("t", user_id="u")
        resumed_status = finished.status
        approval_requests = len(finished.approval_requests)
    except CheckpointConflict as exc:
        resumed_status = f"CheckpointConflict: {exc}"
        approval_requests = None
    return {
        "crash_exit": child.returncode,
        "checkpoint_version_after_crash": None if reopened is None else reopened.version,
        "pending_after_crash": [] if reopened is None else [t.node for t in reopened.frame.pending],
        "effect_after_crash": effect_after_crash,
        "resumed_status": resumed_status,
        "approval_requests_after_resume": approval_requests,
        "effect_after_resume": counter.value(),
        "expected_effects": expected,
        "duplicate_effects": max(0, counter.value() - expected),
        "receipt_count": counter.receipt_count(),
    }


def _memory_tool(store,witness,*,crash=False):
    @tool
    def save_note(text:str)->str:
        """Save an approved note."""
        item=store.put_once(("u","notes"),"note-1",{"text":text})
        _witness(witness)
        if crash:
            os._exit(CRASH_EXIT)
        return item.key
    return save_note

def run_memory_scenario(root):
    """Memory committed before the run completes cannot be duplicated on replay."""
    store_path = Path(root) / "memory.sqlite"
    checkpoint = Path(root) / "agent.sqlite"
    child = subprocess.run(
        [sys.executable, __file__, "--worker", "memory-crash", str(checkpoint), str(store_path)],
        timeout=60, check=False, capture_output=True, text=True)
    items_after_first = len(SQLiteStore(store_path).search(("u", "notes")))
    reopened = SQLiteSaver(checkpoint).get("t")
    witness=Path(root)/"memory-attempts.log"
    attempts_before=_witness_count(witness)
    store=SQLiteStore(store_path)
    replay_agent=create_agent(FakeChatModel([AIMessage("done")]),[_memory_tool(store,witness)],
                              checkpointer=SQLiteSaver(checkpoint),approval_tools=["save_note"])
    successful_result=False
    try:
        resumed=replay_agent.resume("t",user_id="u")
        resumed_status=resumed.status
        successful_result=any(isinstance(m,ToolMessage) and m.tool_call_id=="n1" and
                              m.status=="success" and m.content=="note-1" for m in resumed.messages)
    except CheckpointConflict as exc:
        resumed_status=f"CheckpointConflict: {exc}"
    items_after_replay = len(SQLiteStore(store_path).search(("u", "notes")))
    return {
        "crash_exit": child.returncode,
        "pending_after_crash": [] if reopened is None else [t.node for t in reopened.frame.pending],
        "items_after_first_attempt": items_after_first,
        "items_after_replay": items_after_replay,
        "duplicate_memory_writes": items_after_replay - items_after_first,
        "write_attempts_after_crash":attempts_before,
        "write_attempts_after_resume":_witness_count(witness),
        "replayed_tool_success":successful_result,
        "resumed_status": resumed_status,
    }


def worker(argv):
    kind = argv[0]
    if kind == "exit":
        os._exit(int(argv[1]))
    if kind=="checkpoint":
        checkpoint,effects=argv[1:3]
        runtime,_=_counter_graph(checkpoint,effects)
        cp=runtime.saver.get("t")
        runtime.advance("t",cp.version)
        os._exit(CRASH_EXIT)
    if kind == "counter":
        checkpoint, effects, crash_at = argv[1], argv[2], argv[3]
        runtime, _ = _counter_graph(checkpoint, effects, crash_at)
        runtime.resume("t")
        raise SystemExit("crash boundary not reached")
    if kind == "agent-crash":
        checkpoint, store_path, effects_file, crash_at = argv[1], argv[2], argv[3], argv[4]
        counter = IdempotentCounter(effects_file)

        class Model(FakeChatModel):
            def _generate(self, messages):
                if crash_at == "before_model":
                    os._exit(CRASH_EXIT)
                return super()._generate(messages)

        agent = create_agent(
            Model([AIMessage("", tool_calls=(
                ToolCall.create("n1", "save_note", {"text": "approved"}),)),
                AIMessage("done")]),
            [_note_tool(counter)], checkpointer=SQLiteSaver(checkpoint),
            approval_tools=["save_note"], store=SQLiteStore(store_path))
        paused = agent.invoke("save a note", thread_id="t", user_id="u")
        if crash_at == "approval_before_tool":
            agent._durable.advance("t", paused.version,
                                   {"_approval_decisions": {"n1": "approve"}})
        os._exit(CRASH_EXIT)
    if kind == "memory-crash":
        checkpoint, store_path = argv[1], argv[2]
        store = SQLiteStore(store_path)

        witness=Path(checkpoint).parent/"memory-attempts.log"
        agent=create_agent(FakeChatModel([
            AIMessage("",tool_calls=(ToolCall.create("n1","save_note",{"text":"approved"}),)),
            AIMessage("done")]),[_memory_tool(store,witness,crash=True)],
            checkpointer=SQLiteSaver(checkpoint),approval_tools=["save_note"])
        paused=agent.invoke("save",thread_id="t",user_id="u")
        agent.resume("t",user_id="u",expected_version=paused.version,run_id=paused.run_id,
                     decisions={"n1":"approve"})
        raise SystemExit("crash boundary not reached")
    raise SystemExit(f"unknown worker {kind}")


def violations(scenario,row):
    errors=[]
    def check(condition,label):
        if not condition:
            errors.append(label)
    check(row.get("crash_exit")==CRASH_EXIT,"expected_crash_exit")
    check(not row.get("worker_traceback",False),"no_worker_traceback")
    if scenario=="memory_before_completion":
        check(row.get("pending_after_crash")==["tools"],"pending_tool")
        check(row.get("items_after_first_attempt")==row.get("items_after_replay")==1,"single_note")
        check(row.get("duplicate_memory_writes")==0,"no_duplicate_note")
        check(row.get("write_attempts_after_crash")==1 and row.get("write_attempts_after_resume")==2,"actual_replay")
        check(row.get("replayed_tool_success") is True,"correlated_success_result")
        check(row.get("resumed_status")=="completed","terminal_status")
    elif scenario in ("before_model","approval_before_tool"):
        expected=1 if scenario=="approval_before_tool" else 0
        check(row.get("pending_after_crash")==(["tools"] if expected else ["model"]),"pending_boundary")
        check(row.get("effect_after_crash")==0 and row.get("effect_after_resume")==expected,"effect_count")
        check(row.get("receipt_count")==expected,"receipt_count")
        check(row.get("resumed_status")=="completed","terminal_status")
        check(row.get("duplicate_effects")==0,"no_duplicate_effect")
    else:
        expected_version=0 if scenario=="after_model_before_commit" else 1
        check(row.get("checkpoint_version_after_crash")==expected_version,"checkpoint_version")
        check(row.get("pending_after_crash")==(["model"] if expected_version==0 else ["apply"]),"pending_boundary")
        check(row.get("effect_after_crash")== (7 if scenario=="effect_before_checkpoint" else 0),"pre_recovery_effect")
        check(row.get("effect_after_resume")==row.get("final_total")==7,"final_effect")
        check(row.get("receipt_count")==1 and row.get("duplicate_effects")==0,"idempotency_receipt")
        check(row.get("final_version")==2,"final_version")
        check(row.get("model_attempts_after_crash")==1,"model_completed_before_crash")
        check(row.get("model_attempts_after_resume")== (2 if expected_version==0 else 1),"committed_step_not_replayed")
        if scenario=="after_checkpoint_commit":
            check(row.get("resume_replayed_a_committed_step") is False,"committed_barrier_not_replayed")
    return errors

def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", nargs=argparse.REMAINDER)
    parser.add_argument("--out", default="experiments/framework_evaluation/results/failure-injection.jsonl")
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)
    if args.worker:
        worker(args.worker)
        return 0

    wanted = {s.strip() for s in args.only.split(",") if s.strip()}
    if wanted-set(SCENARIOS):
        parser.error("unknown crash scenario")
    rows = []
    started = time.perf_counter()
    for scenario in SCENARIOS:
        if wanted and scenario not in wanted:
            continue
        with TemporaryDirectory() as root:
            if scenario in ("before_model", "approval_before_tool"):
                result = run_agent_scenario(root, scenario)
            elif scenario in ("before_tool", "effect_before_checkpoint"):
                result = run_counter_scenario(root, scenario)
            elif scenario == "after_model_before_commit":
                result = run_counter_scenario(root, scenario)
            elif scenario == "after_checkpoint_commit":
                result = run_checkpoint_scenario(root)
            else:
                result = run_memory_scenario(root)
        errors=violations(scenario,result)
        row = {"scenario": scenario, **result,"violations":errors,"passed":not errors}
        rows.append(row)
        print(json.dumps(row), flush=True)

    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = out.with_name(f"{out.stem}-{stamp}{out.suffix}")
    with out.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    print(json.dumps({"scenarios": len(rows), "elapsed_ms": int((time.perf_counter()-started)*1000),
                      "artifact": str(out)}, indent=2))
    return int(not rows or any(not row["passed"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
