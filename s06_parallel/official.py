from langchain_core.runnables import RunnableLambda, RunnablePassthrough, RunnableBranch

if __name__ == "__main__":
    fanout = {"original": RunnablePassthrough(), "double": lambda x: x*2} | RunnableLambda(lambda x: x)
    print(fanout.invoke(5))
    print(RunnableBranch((lambda x: x < 0, lambda x: "negative"), lambda x: "nonnegative").invoke(-2))
