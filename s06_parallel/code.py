from mini_langchain.core.runnable import RunnableLambda, RunnablePassthrough, RunnableBranch

def main():
    fanout = {"original": RunnablePassthrough(), "double": lambda x: x*2} | RunnableLambda(lambda x: x)
    print(fanout.invoke(5))
    route = RunnableBranch((lambda x: x < 0, lambda x: "negative"), lambda x: "nonnegative")
    print(route.invoke(-2))

if __name__ == "__main__":
    main()
