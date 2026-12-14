from langgraph.graph import StateGraph, START, END
from langgraph.types import Send
from s16_pregel.code import State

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
    print(build().invoke({"numbers":[2,3,4],"squares":[]}))
