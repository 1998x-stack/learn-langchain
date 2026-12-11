from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import SystemMessage, HumanMessage

if __name__ == "__main__":
    model = FakeListChatModel(responses=["A runnable is a composable execution unit."])
    result = model.invoke([SystemMessage(content="Be concise."), HumanMessage(content="What is a runnable?")])
    print("mode: official fake (scripted)")
    print(result.content)
