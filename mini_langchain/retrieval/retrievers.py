from abc import abstractmethod
from copy import deepcopy
import re
from mini_langchain.core.runnable import Runnable, ensure_config
from .documents import Document

_WORD = re.compile(r"[0-9a-z]+")

def lexical_tokens(text):
    """Lowercase alphanumeric words, identifier separators split.

    Splitting on non-alphanumerics means ``tool_call_id`` yields the same
    evidence tokens as a natural-language query about a tool call ID.
    """
    return frozenset(_WORD.findall(text.casefold()))

class BaseRetriever(Runnable[str, list[Document]]):
    def invoke(self, input, config=None):
        ensure_config(config)
        if not isinstance(input, str):
            raise TypeError("query must be text")
        return self._get_relevant_documents(input)

    @abstractmethod
    def _get_relevant_documents(self, query): ...

class VectorStoreRetriever(BaseRetriever):
    """Vector ranking with an optional exact lexical-overlap gate.

    Cosine similarity over hashed bag-of-words is not proof that the query and
    the chunk share a single word: unrelated tokens can collide in the same
    hashed dimension. ``require_lexical_overlap`` therefore rejects candidates
    with no shared word at all, which is what makes abstention possible.
    """
    def __init__(self, store, *, k=4, metadata_filter=None, min_score=None,
                 require_lexical_overlap=False):
        if type(k) is not int or k < 1:
            raise ValueError("k must be positive")
        self.store, self.k = store, k
        self.metadata_filter = deepcopy(metadata_filter)
        self.min_score = min_score
        self.require_lexical_overlap = require_lexical_overlap is True

    def _get_relevant_documents(self, query):
        predicate = None
        if self.require_lexical_overlap:
            wanted = lexical_tokens(query)
            if not wanted:
                return []
            predicate = lambda doc: bool(wanted & lexical_tokens(doc.page_content))
        return self.store.similarity_search(query, self.k,
            metadata_filter=self.metadata_filter, min_score=self.min_score,
            **({"document_filter": predicate} if predicate is not None else {}))
