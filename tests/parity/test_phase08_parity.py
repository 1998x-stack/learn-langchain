import unittest
try:
    from s23_observability.official import run as callback_run
    from s24_integrated.official import run as retrieval_run
except ModuleNotFoundError as exc:
    if exc.name!="langchain_core":
        raise
    callback_run=None

@unittest.skipIf(callback_run is None,"install parity extra")
class IntegrationParity(unittest.TestCase):
    def test_callback_lifecycle(self):
        self.assertEqual(callback_run(),(4,["start","end"]))
    def test_parallel_retrieval(self):
        from s11_vectorstore.code import build_store
        from mini_langchain.core.runnable import RunnableParallel,RunnableLambda
        store=build_store()
        chain=RunnableParallel({"primary":RunnableLambda(lambda _:store.similarity_search("cosine similarity vector store",3)),
                               "alternate":RunnableLambda(lambda _:store.similarity_search("similarity metric ranks chunks",3))})
        actual={k:[d.id for d in v] for k,v in chain.invoke(None).items()}
        self.assertEqual(actual,retrieval_run())
