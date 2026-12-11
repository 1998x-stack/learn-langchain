from mini_langchain.core.prompts import ChatPromptTemplate
from mini_langchain.core.parsers import StrOutputParser
from mini_langchain.models.fake import FakeChatModel

def main():
    prompt = ChatPromptTemplate.from_messages([("system", "Be concise"), ("human", "Explain {topic}")])
    chain = prompt | FakeChatModel(["A composable unit."]) | StrOutputParser()
    print(chain.invoke({"topic": "Runnable"}))

if __name__ == "__main__":
    main()
