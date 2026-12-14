from langgraph.graph import StateGraph, START, END
from s13_state_graph.code import State

def build():
    g=StateGraph(State)
    g.add_node("increment",lambda s:{"x":s["x"]+1})
    g.add_node("double",lambda s:{"answer":s["x"]*2})
    g.add_edge(START,"increment").add_edge("increment","double").add_edge("double",END)
    return g.compile()

if __name__=="__main__":
    print(build().invoke({"x":5}))
