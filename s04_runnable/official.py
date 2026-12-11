from langchain_core.runnables import RunnableLambda
from langchain_core.language_models.fake_chat_models import FakeListChatModel

if __name__ == "__main__":
    print("square:", RunnableLambda(lambda x: x*x).invoke(5))
    print("fake:", FakeListChatModel(responses=["scripted reply"]).invoke("hello").content)
