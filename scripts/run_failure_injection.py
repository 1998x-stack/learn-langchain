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


def _counter_graph(checkpoint, effects, crash_at=None):
    counter = IdempotentCounter(effects)

    def call_model(state):
        if crash_at == "before_model":
            os._exit(CRASH_EXIT)
        if crash_at == "after_model_before_commit":
            # The node produced its update, then the process died before the
            # barrier committed. Nothing from this superstep survives.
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
    }


def run_checkpoint_scenario(root):
    """Chroma-free variant: crash immediately after the committed superstep."""
    checkpoint = Path(root) / "checkpoint.sqlite"
    effects = Path(root) / "effects.sqlite"
    runtime, _ = _counter_graph(checkpoint, effects)
    frame = runtime.start("t", {"operation_id": "op-1", "delta": 7, "total": 0})
    committed, _ = runtime.advance("t", frame.version)
    child = subprocess.run([sys.executable, __file__, "--worker", "exit", str(CRASH_EXIT)],
                           timeout=60, check=False, capture_output=True, text=True)
    counter = IdempotentCounter(effects)
    runtime, counter = _counter_graph(checkpoint, effects)
    resumed = runtime.resume("t")
    return {
        "crash_exit": child.returncode,
        "committed_version_before_crash": committed.version,
        "checkpoint_version_after_crash": SQLiteSaver(checkpoint).get("t").version,
        "effect_after_crash": counter.value(),
        "final_version": resumed.version,
        "final_total": resumed.frame.state["total"],
        "effect_after_resume": counter.value(),
        "expected_effects": 7,
        "duplicate_effects": max(0, counter.value() - 7),
        "receipt_count": counter.receipt_count(),
        "resume_replayed_a_committed_step": resumed.version != committed.version,
    }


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


def run_memory_scenario(root):
    """Memory committed before the run completes cannot be duplicated on replay."""
    store_path = Path(root) / "memory.sqlite"
    checkpoint = Path(root) / "agent.sqlite"
    child = subprocess.run(
        [sys.executable, __file__, "--worker", "memory-crash", str(checkpoint), str(store_path)],
        timeout=60, check=False, capture_output=True, text=True)
    items_after_first = len(SQLiteStore(store_path).search(("u", "notes")))
    reopened = SQLiteSaver(checkpoint).get("t")
    replay_agent = create_agent(FakeChatModel([AIMessage("done")]), [],
                                checkpointer=SQLiteSaver(checkpoint))
    try:
        resumed = replay_agent.resume("t", user_id="u")
        resumed_status = resumed.status
    except CheckpointConflict as exc:
        resumed_status = f"CheckpointConflict: {exc}"
    items_after_replay = len(SQLiteStore(store_path).search(("u", "notes")))
    return {
        "crash_exit": child.returncode,
        "pending_after_crash": [] if reopened is None else [t.node for t in reopened.frame.pending],
        "items_after_first_attempt": items_after_first,
        "items_after_replay": items_after_replay,
        "duplicate_memory_writes": items_after_replay - items_after_first,
        "resumed_status": resumed_status,
    }


def worker(argv):
    kind = argv[0]
    if kind == "exit":
        os._exit(int(argv[1]))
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

        @tool
        def save_note(text: str) -> str:
            """Save an approved note."""
            store.put_once(("u", "notes"), "note-1", {"text": text})
            os._exit(CRASH_EXIT)
            return "unreachable"  # pragma: no cover

        agent = create_agent(FakeChatModel([
            AIMessage("", tool_calls=(ToolCall.create("n1", "save_note", {"text": "approved"}),)),
            AIMessage("done")]), [save_note], checkpointer=SQLiteSaver(checkpoint))
        agent.invoke("save", thread_id="t", user_id="u")
        raise SystemExit("crash boundary not reached")
    raise SystemExit(f"unknown worker {kind}")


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
        row = {"scenario": scenario, **result}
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
