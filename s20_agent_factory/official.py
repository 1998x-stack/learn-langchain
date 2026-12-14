"""Actual official create_agent with deterministic model responses, no network."""
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage,HumanMessage
from langchain_core.outputs import ChatResult,ChatGeneration
from langchain_core.tools import tool

class ScriptedModel(BaseChatModel):
    responses:list[AIMessage]
    index:int=0

    @property
    def _llm_type(self):
        return "scripted-test"

    def bind_tools(self,tools,*,tool_choice=None,**kwargs):
        return self

    def _generate(self,messages,stop=None,run_manager=None,**kwargs):
        reply=self.responses[self.index]
        self.index+=1
        return ChatResult(generations=[ChatGeneration(message=reply)])

@tool
def multiply(a:int,b:int=2)->int:
    """Multiply two integers."""
    return a*b

def run():
    model=ScriptedModel(responses=[AIMessage(content="",tool_calls=[
        {"name":"multiply","args":{"a":3},"id":"c","type":"tool_call"}]),AIMessage(content="6")])
    graph=create_agent(model,tools=[multiply])
    return graph.invoke({"messages":[HumanMessage(content="q")]})

if __name__=="__main__":
    print([(m.type,m.content) for m in run()["messages"]])
