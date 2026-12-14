from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableLambda

class Capture(BaseCallbackHandler):
    def __init__(self):
        self.events=[]
    def on_chain_start(self,serialized,inputs,**kwargs):
        self.events.append("start")
    def on_chain_end(self,outputs,**kwargs):
        self.events.append("end")

def run():
    callback=Capture()
    result=RunnableLambda(lambda x:x+1).invoke(3,{"callbacks":[callback]})
    return result,callback.events

if __name__=="__main__":
    print(run())
