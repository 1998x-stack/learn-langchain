"""Graph composition comparison, using the pinned LangGraph dependency."""
from typing import TypedDict
from langgraph.graph import StateGraph,START,END

class State(TypedDict):
    answer:str

if __name__=="__main__":
    graph=StateGraph(State).add_node("model",lambda s:{"answer":"42"}).add_edge(START,"model").add_edge("model",END).compile()
    print(graph.invoke({}))
