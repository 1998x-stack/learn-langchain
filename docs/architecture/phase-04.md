# Phase 04 acceptance — Retrieval & RAG

- Document provenance with stable source and chunk IDs; exact character offsets, overlap, metadata isolation; explicit local UTF-8 corpus.
- Embeddings interface; stable SHA-256 unsigned lexical hashing with 512 dimensions, L2 normalization. No neural model, no external dependency; collisions and vocabulary mismatch are expected. No DeepSeek embedding endpoint assumed.
- In-memory exact cosine search, atomic batch insertion on validation failure, duplicate ID rejection, finite dimensions, stable tie-break by ID, equality metadata filters, min_score, zero query handling. Single-writer only; do not mutate index during concurrent search. Zero-score candidates can appear unless threshold applied. No ANN/persistence.
- Retriever inherits Runnable. Fixed LCEL retrieves once, abstains without calling model on empty evidence; agentic retrieves zero or multiple times via the bounded tool loop. Successful tool results are the only accepted evidence for agentic answers. Citation membership is syntactic only; it does not prove entailment or protect against prompt injection. The model can ignore the instruction; caller must check citations_valid. No production security claim.
- Benchmark uses eight authored passages and ten labeled queries (nine positive, one negative); macro source-level recall@k, MRR@k, hit rate and negative empty rate. k is chunk count; duplicate source chunks consume rank positions. 3 window sizes x 3 k values. Reference answers are not scored. Small fixture, no generalization claims, no latency or token comparison.
- Default RAG answers are scripted, retrieval actually runs. --live opts into model inference, embeddings remain lexical. Agentic tool protocol supports DeepSeek/OpenAI; Anthropic tool calling still unsupported.
- Official parity uses same embedding implementation to isolate vector ranking, not to test embedding model quality. Official InMemoryVectorStore requires NumPy. No full API compatibility.

Run cumulative CI, demos, and python -m benchmarks.retrieval_eval. Inspect JSON output for per-query ranks and metrics.
