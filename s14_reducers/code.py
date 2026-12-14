from typing import TypedDict, Annotated
import operator
from mini_langchain.graph import StateGraph, START, END, add_messages
from mini_langchain.core.messages import HumanMessage

class State(TypedDict):
    items: Annotated[list[str],operator.add]

def build():
    g=StateGraph(State)
    g.add_node("left",lambda s: {"items":["left"]})
    g.add_node("right",lambda s: {"items":["right"]})
    g.add_edge(START,"left").add_edge(START,"right")
    g.add_edge("left",END).add_edge("right",END)
    return g.compile()

if __name__=="__main__":
    print(build().invoke({"items":[]}))
    print(add_messages([HumanMessage("old",id="m1")],[HumanMessage("new",id="m1")]))
