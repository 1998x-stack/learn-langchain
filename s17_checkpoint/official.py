"""Official in-memory checkpoint contract; local SQLite crash test is in code.py."""
from typing import TypedDict
from langgraph.graph import StateGraph,START,END
from langgraph.checkpoint.memory import InMemorySaver

class State(TypedDict):
    n:int

def build():
    return StateGraph(State).add_node("inc",lambda s:{"n":s["n"]+1}).add_edge(START,"inc").add_edge("inc",END).compile(checkpointer=InMemorySaver())

if __name__=="__main__":
    graph=build()
    config={"configurable":{"thread_id":"a"}}
    print(graph.invoke({"n":2},config))
    print(graph.get_state(config).values)
