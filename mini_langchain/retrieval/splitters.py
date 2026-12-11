"""Character windows with explicit overlap and exact source offsets."""
from .documents import Document

class TextSplitter:
    def __init__(self, chunk_size=180, chunk_overlap=30):
        if (type(chunk_size) is not int or type(chunk_overlap) is not int
                or chunk_size <= 0 or not 0 <= chunk_overlap < chunk_size):
            raise ValueError("require 0 <= overlap < size")
        self.chunk_size, self.chunk_overlap = chunk_size, chunk_overlap

    def split_documents(self, documents):
        result, seen = [], set()
        for doc in documents:
            if not doc.id or doc.id in seen:
                raise ValueError("unique source document IDs required")
            if "start_index" in doc.metadata or "end_index" in doc.metadata:
                raise ValueError("split source documents, not existing chunks")
            seen.add(doc.id)
            start = 0
            while start < len(doc.page_content):
                end = min(start + self.chunk_size, len(doc.page_content))
                content = doc.page_content[start:end]
                if content.strip():
                    result.append(Document(content, {
                        **doc.metadata, "parent_id": doc.id,
                        "start_index": start, "end_index": end,
                    }, id=f"{doc.id}#{start}"))
                if end == len(doc.page_content):
                    break
                start = end - self.chunk_overlap
        return result
