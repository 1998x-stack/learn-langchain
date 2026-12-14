"""Official Runnable wrappers as a lower-level composition comparison."""
from langchain_core.runnables import RunnableLambda

if __name__=="__main__":
    trace=[]
    def wrap(name,handler):
        def run(x):
            trace.append(name+":enter")
            result=handler.invoke(x)
            trace.append(name+":exit")
            return result
        return RunnableLambda(run)
    print(wrap("outer",wrap("inner",RunnableLambda(lambda x:x*2))).invoke(3),trace)
