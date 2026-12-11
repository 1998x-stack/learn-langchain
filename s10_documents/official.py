from langchain_core.documents import Document
from s10_documents.code import load_corpus

if __name__ == "__main__":
    for doc in load_corpus()[:2]:
        official = Document(id=doc.id,page_content=doc.page_content,metadata=doc.metadata)
        print(official.id,official.metadata)
