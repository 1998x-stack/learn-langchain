from mini_langchain.agents import create_agent
from mini_langchain.agents.middleware import AgentMiddleware,SkillRouter,ModelRouter
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import AIMessage,ToolCall
from s08_tools.code import multiply

class Trace(AgentMiddleware):
    def __init__(self,name,events):
        self.name,self.events=name,events
    def before_agent(self,state,runtime): self.events.append(self.name+":before_agent")
    def before_model(self,request):
        self.events.append(self.name+":before_model")
        return request
    def wrap_model_call(self,request,handler):
        self.events.append(self.name+":model_enter")
        response=handler(request)
        self.events.append(self.name+":model_exit")
        return response
    def after_model(self,response,runtime):
        self.events.append(self.name+":after_model")
        return response
    def wrap_tool_call(self,request,handler):
        self.events.append(self.name+":tool_enter")
        result=handler(request)
        self.events.append(self.name+":tool_exit")
        return result
    def after_agent(self,state,runtime): self.events.append(self.name+":after_agent")

def main():
    events=[]
    chosen=FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("c","multiply",{"a":3}),)),AIMessage("6")])
    default=FakeChatModel([])
    agent=create_agent(default,[multiply],middleware=[
        Trace("outer",events),Trace("inner",events),
        ModelRouter({"math":chosen}),SkillRouter({"math":["multiply"]})])
    result=agent.invoke("calculate",attributes={"skill":"math","model_route":"math"})
    print(result.answer,events)

if __name__=="__main__":
    main()
