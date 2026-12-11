from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.language_models.fake_chat_models import FakeListChatModel

if __name__ == "__main__":
    prompt = ChatPromptTemplate.from_messages([("system", "Be concise"), ("human", "Explain {topic}")])
    print((prompt | FakeListChatModel(responses=["A composable unit."]) | StrOutputParser()).invoke({"topic": "Runnable"}))
