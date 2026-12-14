"""Actual deterministic runtime observations, not model performance."""
import json
from s16_pregel.code import build

def evaluate():
    result=[]
    for workers in (1,2,4):
        events=list(build().stream_steps({"numbers":[2,3,4],"squares":[]},
                                        {"max_concurrency":workers}))
        result.append({"max_concurrency":workers,"supersteps":len(events),
            "task_count":sum(len(e.tasks) for e in events),
            "final_total":events[-1].state["total"],
            "steps":[{"step":e.step,"tasks":e.tasks,"state":e.state,"next":e.next_nodes}
                     for e in events]})
    return result

if __name__=="__main__":
    for row in evaluate():
        print(json.dumps(row))
