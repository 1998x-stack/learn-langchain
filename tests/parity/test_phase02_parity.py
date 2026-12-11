import unittest
from mini_langchain.core.runnable import RunnableLambda, RunnableParallel, RunnableBranch, RunnableGenerator
from mini_langchain.core.prompts import ChatPromptTemplate
from mini_langchain.core.parsers import StrOutputParser
from mini_langchain.models.fake import FakeChatModel
try:
    from langchain_core.runnables import RunnableLambda as L, RunnableParallel as P, RunnableBranch as B, RunnableGenerator as G
    from langchain_core.prompts import ChatPromptTemplate as C
    from langchain_core.output_parsers import StrOutputParser as S
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
except ModuleNotFoundError as exc:
    if exc.name != "langchain_core":
        raise
    L = None

@unittest.skipIf(L is None, "install optional parity extra")
class PhaseTwoParity(unittest.TestCase):
    def test_sequence_batch(self):
        ours = RunnableLambda(lambda x:x+1) | (lambda x:x*2)
        official = L(lambda x:x+1) | (lambda x:x*2)
        self.assertEqual(ours.batch([1,2,3]), official.batch([1,2,3]))

    def test_prompt_chain(self):
        messages = [("human","Explain {topic}")]
        ours = ChatPromptTemplate.from_messages(messages) | FakeChatModel(["ok"]) | StrOutputParser()
        official = C.from_messages(messages) | FakeListChatModel(responses=["ok"]) | S()
        self.assertEqual(ours.invoke({"topic":"LCEL"}), official.invoke({"topic":"LCEL"}))

    def test_parallel_branch(self):
        steps = {"a":lambda x:x+1, "b":lambda x:x*2}
        self.assertEqual(RunnableParallel(steps).invoke(4), P(steps).invoke(4))
        branches = ((lambda x:x<0,lambda x:"negative"), lambda x:"other")
        for x in (-1,0,2):
            self.assertEqual(RunnableBranch(*branches).invoke(x), B(*branches).invoke(x))

    def test_stream_chunks(self):
        from collections.abc import Iterator
        def split(chunks: Iterator[str]) -> Iterator[str]:
            for s in chunks:
                yield from s
        self.assertEqual(list((RunnableGenerator(split) | StrOutputParser()).stream("abc")),
                         list((G(split) | S()).stream("abc")))
