from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

if __name__ == "__main__":
    for m in [SystemMessage(content="Be concise."), HumanMessage(content="Hello"), AIMessage(content="Hi")]:
        print(type(m).__name__, m.type, m.content)
