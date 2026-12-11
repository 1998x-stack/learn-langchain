import unittest
from mini_langchain.core.messages import HumanMessage, SystemMessage, AIMessage
from mini_langchain.models.fake import FakeChatModel

try:
    from langchain_core.messages import HumanMessage as OfficialHuman, SystemMessage as OfficialSystem, AIMessage as OfficialAI
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
except ModuleNotFoundError as exc:
    if exc.name != "langchain_core":
        raise
    FakeListChatModel = None

@unittest.skipIf(FakeListChatModel is None, "install optional parity extra")
class PhaseOneParity(unittest.TestCase):
    def test_text_roles(self):
        for ours, official, role in [(HumanMessage("q"), OfficialHuman(content="q"), "human"),
                                      (SystemMessage("s"), OfficialSystem(content="s"), "system"),
                                      (AIMessage("a"), OfficialAI(content="a"), "ai")]:
            self.assertEqual(ours.content, official.content)
            self.assertEqual(official.type, role)

    def test_invoke_content(self):
        ours = FakeChatModel(["first", "second"])
        official = FakeListChatModel(responses=["first", "second"])
        for query in ["q1", "q2"]:
            self.assertEqual(ours.invoke(query).content, official.invoke(query).content)
