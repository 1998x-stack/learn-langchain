# Pinned source mapping — Phase 04

- [Document](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/documents/base.py): content, metadata, ID.
- [Embeddings](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/embeddings/embeddings.py): document batch and query embedding methods.
- [InMemoryVectorStore](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/vectorstores/in_memory.py): dict-backed exact cosine ranking; upstream NumPy, mini stdlib; differences in IDs, filters, zero vector and ties documented.
- [BaseRetriever](https://github.com/langchain-ai/langchain/blob/8026ff076cee81e111c2deea4ab9e20d5c254fa7/libs/core/langchain_core/retrievers.py): Runnable contract returning documents; upstream callbacks and richer serialization deferred.
- Fixed RAG reuses S05/S06; agentic RAG reuses S08/S09. No graph runtime dependency yet. Text splitter is independently authored fixed character window, not upstream RecursiveCharacterTextSplitter.

Parity package remains separately pinned; source commit is a reading baseline, not asserted identical to installed release.
