from langgraph.graph import StateGraph, START, END, add_messages
from langchain_core.messages import HumanMessage
from s14_reducers.code import State

def build():
    g=StateGraph(State)
    g.add_node("left",lambda s:{"items":["left"]})
    g.add_node("right",lambda s:{"items":["right"]})
    g.add_edge(START,"left").add_edge(START,"right")
    g.add_edge("left",END).add_edge("right",END)
    return g.compile()

if __name__=="__main__":
    print(build().invoke({"items":[]}))
    print(add_messages([HumanMessage(content="old",id="m1")],[HumanMessage(content="new",id="m1")]))
