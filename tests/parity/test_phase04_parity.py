import unittest
from mini_langchain.retrieval.documents import Document
from mini_langchain.retrieval.vectorstores import InMemoryVectorStore
from mini_langchain.retrieval.embeddings import HashEmbeddings
try:
    from langchain_core.documents import Document as D
    from langchain_core.vectorstores import InMemoryVectorStore as V
    from s11_vectorstore.official import OfficialHashEmbeddings
except ModuleNotFoundError as exc:
    if exc.name != "langchain_core":
        raise
    V=None

@unittest.skipIf(V is None,"install parity extra")
class RetrievalParity(unittest.TestCase):
    def test_cosine_rank(self):
        docs=[("a","cosine vector"),("b","cosine"),("c","approval")]
        mini=InMemoryVectorStore(HashEmbeddings())
        mini.add_documents([Document(t,{},i) for i,t in docs])
        official=V(OfficialHashEmbeddings())
        official.add_documents([D(id=i,page_content=t) for i,t in docs])
        a=mini.similarity_search_with_score("cosine vector",k=3)
        b=official.similarity_search_with_score("cosine vector",k=3)
        self.assertEqual([d.id for d,s in a],[d.id for d,s in b])
        for (_,x),(_,y) in zip(a,b):
            self.assertAlmostEqual(x,float(y),places=6)
