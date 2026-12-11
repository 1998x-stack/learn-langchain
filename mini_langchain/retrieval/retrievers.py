from abc import abstractmethod
from copy import deepcopy
from mini_langchain.core.runnable import Runnable, ensure_config
from .documents import Document

class BaseRetriever(Runnable[str, list[Document]]):
    def invoke(self, input, config=None):
        ensure_config(config)
        if not isinstance(input, str):
            raise TypeError("query must be text")
        return self._get_relevant_documents(input)

    @abstractmethod
    def _get_relevant_documents(self, query): ...

class VectorStoreRetriever(BaseRetriever):
    def __init__(self, store, *, k=4, metadata_filter=None, min_score=None):
        self.store, self.k = store, k
        self.metadata_filter = deepcopy(metadata_filter)
        self.min_score = min_score

    def _get_relevant_documents(self, query):
        return self.store.similarity_search(query, self.k,
            metadata_filter=self.metadata_filter, min_score=self.min_score)
