from typing import TypedDict
from mini_langchain.graph import StateGraph, START, END, Command
from mini_langchain.agents.graph_agent import GraphAgent
from mini_langchain.core.messages import AIMessage, ToolCall
from mini_langchain.models.fake import FakeChatModel
from s08_tools.code import multiply

class State(TypedDict):
    n: int

def build():
    g=StateGraph(State)
    def count(s):
        n=s["n"]+1
        return Command(update={"n":n},goto="count" if n<3 else END)
    g.add_node("count",count,destinations=("count",END)).add_edge(START,"count")
    return g.compile()

if __name__=="__main__":
    print(build().invoke({"n":0}))
    model=FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("c1","multiply",{"a":6,"b":7}),)),AIMessage("42")])
    result=GraphAgent(model,[multiply]).invoke("Use multiply")
    print(result.answer,result.model_calls,result.tool_calls)
