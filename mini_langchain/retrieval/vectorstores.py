"""Brute-force cosine index. No external service, ANN, or hidden ranking."""
from copy import deepcopy
import math
from .documents import Document

def _vector(value, dimension=None):
    values = tuple(value)
    if not values or (dimension is not None and len(values) != dimension):
        raise ValueError("embedding dimension mismatch")
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in values):
        raise ValueError("embedding must be finite numeric values")
    scale = max(map(abs, values))
    if not scale:
        return tuple(0.0 for _ in values)
    scaled = tuple(x / scale for x in values)
    norm = math.hypot(*scaled)
    return tuple(x / norm for x in scaled)

class InMemoryVectorStore:
    def __init__(self, embedding):
        self.embedding = embedding
        self._entries = {}
        self._dimension = None

    def add_documents(self, documents):
        docs = list(documents)
        ids = [d.id for d in docs]
        if any(not isinstance(d, Document) or not d.id for d in docs):
            raise ValueError("documents need explicit IDs")
        if len(set(ids)) != len(ids) or set(ids) & self._entries.keys():
            raise ValueError("duplicate document ID")
        if not docs:
            return []
        raw = list(self.embedding.embed_documents([d.page_content for d in docs]))
        if len(raw) != len(docs):
            raise ValueError("embedding count mismatch")
        dimension = self._dimension
        staged = {}
        for doc, vector in zip(docs, raw):
            normalized = _vector(vector, dimension)
            dimension = len(normalized)
            staged[doc.id] = (deepcopy(doc), normalized)
        self._entries.update(staged)
        self._dimension = dimension
        return ids

    def similarity_search_with_score(self, query, k=4, *, metadata_filter=None, min_score=None,
                                     document_filter=None):
        if type(k) is not int or k < 1:
            raise ValueError("k must be positive")
        if min_score is not None and (type(min_score) not in (int,float) or not -1 <= min_score <= 1):
            raise ValueError("min_score must be in [-1, 1]")
        if metadata_filter is not None and not isinstance(metadata_filter, dict):
            raise TypeError("metadata_filter must be a dictionary")
        if document_filter is not None and not callable(document_filter):
            raise TypeError("document_filter must be callable")
        if not self._entries:
            return []
        q = _vector(self.embedding.embed_query(query), self._dimension)
        if not any(q):
            return []
        hits = []
        for doc, vector in self._entries.values():
            if metadata_filter and any(key not in doc.metadata or doc.metadata[key] != value
                                       for key,value in metadata_filter.items()):
                continue
            # Predicate sees an isolated document; rejected candidates never occupy Top-K.
            if document_filter is not None and not document_filter(deepcopy(doc)):
                continue
            score = max(-1.0, min(1.0, math.fsum(a*b for a,b in zip(q,vector))))
            if min_score is None or score >= min_score:
                hits.append((doc, score))
        hits.sort(key=lambda hit: (-hit[1], hit[0].id))
        return [(deepcopy(doc), score) for doc, score in hits[:k]]

    def similarity_search(self, query, k=4, **kwargs):
        return [doc for doc, _ in self.similarity_search_with_score(query, k, **kwargs)]

    def as_retriever(self, **kwargs):
        from .retrievers import VectorStoreRetriever
        return VectorStoreRetriever(self, **kwargs)
