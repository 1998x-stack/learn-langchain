from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from mini_langchain.retrieval.embeddings import HashEmbeddings
from s10_documents.code import load_corpus

class OfficialHashEmbeddings(Embeddings):
    def __init__(self):
        self.inner = HashEmbeddings()
    def embed_documents(self,texts):
        return self.inner.embed_documents(texts)
    def embed_query(self,text):
        return self.inner.embed_query(text)

if __name__ == "__main__":
    store = InMemoryVectorStore(OfficialHashEmbeddings())
    store.add_documents([Document(id=d.id,page_content=d.page_content,metadata=d.metadata) for d in load_corpus()])
    print([(d.id,round(float(s),4)) for d,s in store.similarity_search_with_score("cosine similarity vector store",k=3)])
