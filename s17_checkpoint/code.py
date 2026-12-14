"""A real subprocess crash between local effect and checkpoint commit."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import TypedDict
from mini_langchain.graph import StateGraph,START,END
from mini_langchain.persistence.sqlite import SQLiteSaver,DurableGraph
from mini_langchain.persistence.effects import IdempotentCounter

class State(TypedDict):
    operation_id:str
    delta:int
    total:int

def build(checkpoint_path,effect_path,*,crash=False):
    counter=IdempotentCounter(effect_path)
    def apply(state):
        total=counter.apply(state["operation_id"],state["delta"])
        if crash:
            os._exit(71) # deliberately terminate without cleanup
        return {"total":total}
    graph=StateGraph(State).add_node("apply",apply).add_edge(START,"apply").add_edge("apply",END).compile()
    return DurableGraph(graph,SQLiteSaver(checkpoint_path),graph_revision="counter-v1"),counter

def experiment(root):
    checkpoint=Path(root)/"checkpoint.sqlite"
    effects=Path(root)/"effects.sqlite"
    runtime,counter=build(checkpoint,effects)
    initial=runtime.start("demo",{"operation_id":"demo-op-1","delta":7})
    child=subprocess.run([sys.executable,"-m","s17_checkpoint.code","--crash-worker",
                          str(checkpoint),str(effects)],timeout=20,check=False)
    if child.returncode!=71:
        raise RuntimeError("expected injected crash")
    before=SQLiteSaver(checkpoint).get("demo")
    after_effect=counter.value()
    runtime,counter=build(checkpoint,effects)
    final=runtime.resume("demo")
    return {"initial_version":initial.version,"crash_exit":child.returncode,
        "checkpoint_version_after_crash":before.version,"pending_after_crash":[t.node for t in before.frame.pending],
        "effect_after_crash":after_effect,"final_version":final.version,
        "final_total":final.frame.state["total"],"effect_after_resume":counter.value(),
        "receipt_count":counter.receipt_count()}

def main():
    import json
    p=argparse.ArgumentParser()
    p.add_argument("--crash-worker",nargs=2)
    args=p.parse_args()
    if args.crash_worker:
        runtime,_=build(*args.crash_worker,crash=True)
        runtime.resume("demo")
        raise RuntimeError("crash not reached")
    with TemporaryDirectory() as root:
        print(json.dumps(experiment(root)))

if __name__=="__main__":
    main()
