from pathlib import Path
import json
from mini_langchain.retrieval.documents import Document
from mini_langchain.retrieval.loaders import TextLoader
from mini_langchain.retrieval.splitters import TextSplitter

ROOT = Path(__file__).resolve().parents[1] / "datasets" / "technical_corpus"

def load_corpus():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    docs = []
    for row in manifest:
        doc = TextLoader(ROOT / row["path"],source=row["id"]).load()[0]
        docs.append(Document(doc.page_content,{**doc.metadata,"topic":row["topic"]},doc.id))
    return docs

def main():
    documents = load_corpus()
    chunks = TextSplitter(100,20).split_documents(documents)
    print("sources:",len(documents),"chunks:",len(chunks))
    for doc in chunks[:3]:
        print(doc.id,doc.metadata,repr(doc.page_content))

if __name__ == "__main__":
    main()
