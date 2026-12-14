from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
from s15_routing.code import State

def build():
    g=StateGraph(State)
    def count(s):
        n=s["n"]+1
        return Command(update={"n":n},goto="count" if n<3 else END)
    g.add_node("count",count,destinations=("count",END)).add_edge(START,"count")
    return g.compile()

if __name__=="__main__":
    print(build().invoke({"n":0}))
