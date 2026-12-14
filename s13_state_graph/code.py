from typing import TypedDict
from mini_langchain.graph import StateGraph, START, END

class State(TypedDict):
    x: int
    answer: int

def build():
    graph=StateGraph(State)
    graph.add_node("increment",lambda s: {"x":s["x"]+1})
    graph.add_node("double",lambda s: {"answer":s["x"]*2})
    graph.add_edge(START,"increment").add_edge("increment","double").add_edge("double",END)
    return graph.compile()

if __name__=="__main__":
    print(build().invoke({"x":5}))
