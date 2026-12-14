from typing import TypedDict
from langgraph.graph import StateGraph,START,END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt,Command

class State(TypedDict):
    approved:bool

def build():
    def review(s):
        return {"approved":interrupt("approve?")}
    return StateGraph(State).add_node("review",review).add_edge(START,"review").add_edge("review",END).compile(checkpointer=InMemorySaver())

if __name__=="__main__":
    graph=build()
    cfg={"configurable":{"thread_id":"demo"}}
    print(graph.invoke({},cfg))
    print(graph.invoke(Command(resume=True),cfg))
