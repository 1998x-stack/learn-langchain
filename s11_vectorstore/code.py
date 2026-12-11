from mini_langchain.retrieval.embeddings import HashEmbeddings
from mini_langchain.retrieval.vectorstores import InMemoryVectorStore
from mini_langchain.retrieval.splitters import TextSplitter
from s10_documents.code import load_corpus

def build_store(chunk_size=180, overlap=30):
    store = InMemoryVectorStore(HashEmbeddings())
    store.add_documents(TextSplitter(chunk_size,overlap).split_documents(load_corpus()))
    return store

def main():
    for doc,score in build_store().similarity_search_with_score("cosine similarity vector store",k=3):
        print(doc.id,round(score,4),doc.page_content)

if __name__ == "__main__":
    main()
