from typing import TypedDict, Annotated
import operator
from mini_langchain.graph import StateGraph, START, END, Send

class State(TypedDict):
    numbers: list[int]
    squares: Annotated[list[int],operator.add]
    total: int

def build():
    g=StateGraph(State)
    g.add_node("dispatch",lambda s:{})
    g.add_node("square",lambda s:{"squares":[s["number"]**2]})
    g.add_node("sum",lambda s:{"total":sum(s["squares"])})
    g.add_edge(START,"dispatch")
    g.add_conditional_edges("dispatch",lambda s:[Send("square",{"number":n}) for n in s["numbers"]] or ["sum"])
    g.add_edge("square","sum").add_edge("sum",END)
    return g.compile()

if __name__=="__main__":
    for step in build().stream_steps({"numbers":[2,3,4],"squares":[]}):
        print(step.step,step.tasks,step.state,step.next_nodes)
