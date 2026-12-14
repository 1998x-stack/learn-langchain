# 10 — Retrieval evaluation and the abstention defect

Runner: `python -m benchmarks.retrieval_eval --gate both`
Corpus: `datasets/technical_corpus/` (8 sources, 10 queries: 9 positive, 1 negative)
Ranking: brute-force cosine over 512-dimension unsigned hashed bag-of-words, `min_score = 0.01`

## Measured result before and after the fix

| chunk / overlap | k | recall | MRR | negative_empty_rate (score only) | negative_empty_rate (lexical gate) |
|---|---|---|---|---|---|
| 100 / 20 | 1 | 0.944 | 1.000 | 0.0 | 1.0 |
| 100 / 20 | 3 | 1.000 | 1.000 | 0.0 | 1.0 |
| 100 / 20 | 5 | 1.000 | 1.000 | 0.0 | 1.0 |
| 180 / 30 | 1 | 0.833 | 0.889 | 0.0 | 1.0 |
| 180 / 30 | 3 | 1.000 | 0.944 | 0.0 | 1.0 |
| 180 / 30 | 5 | 1.000 | 0.944 | 0.0 | 1.0 |
| 280 / 40 | 1 | 0.833 | 0.889 | 0.0 | 1.0 |
| 280 / 40 | 3 | 1.000 | 0.944 | 0.0 | 1.0 |
| 280 / 40 | 5 | 1.000 | 0.944 | 0.0 | 1.0 |

Recall and MRR are **identical** for every configuration with and without the gate. Only the
abstention metric changes. That is the strongest available evidence that the gate is not
overfitted to this dataset: it removes nothing relevant.

## Root cause of `negative_empty_rate = 0.0`

Direct measurement of the negative query `zzzquux nonexistent extraterrestrial recipe`:

```
query non-zero dimensions: {160: 0.5, 256: 0.5, 505: 0.5, 507: 0.5}
top hits (min_score=0.01): runnable#150 0.176777, checkpoint#0 0.083333, retrieval#0 0.082199
```

The corpus contains none of those four words. The score is not zero because hashing is
**unsigned**: a document token that hashes into dimension 160, 256, 505 or 507 contributes
`+1` just as if it were the query token. For a document with 8 distinct tokens, one collision
of weight `1` against a unit-normalized query component `0.5` and a document component
`1/√8 ≈ 0.354` gives `0.5 × 0.354 ≈ 0.177` — exactly the observed value.

Consequences:

1. `min_score = 0.01` is far below the collision noise floor of this embedding (~0.18). No
   threshold can separate "relevant" from "collision" for short queries.
2. Cosine similarity of hashed bag-of-words is therefore **not** evidence that the query and
   the chunk share even one word.

## Fix chosen and rejected alternatives

| Option | Verdict |
|---|---|
| Raise `min_score` | Rejected: the noise floor overlaps the score of relevant short queries; it would trade recall for abstention. |
| Signed feature hashing | Rejected as insufficient: it makes collisions cancel in expectation but a single collision still yields ±0.18, so abstention stays a coin flip. |
| Exact lexical-overlap gate in the retriever | **Chosen**: deterministic, explainable, zero cost, and measured to preserve recall/MRR exactly. |
| Neural embedding provider | Optional only. The gateway exposes `bge-m3-b300/bge-m3` (1024 dims, verified), but a Chat Completions model must never be reused as an embedding API, and an offline default must stay dependency-free. Documented as a follow-up, not implemented. |
| Tuning the corpus or queries | Rejected outright: that would be fitting metadata to the metric. |

## Gate definition

```python
_WORD = re.compile(r"[0-9a-z]+")
def lexical_tokens(text): return frozenset(_WORD.findall(text.casefold()))
```

Splitting on non-alphanumerics is deliberate: `tool_call_id` yields `tool`, `call`, `id`, so
a natural-language question about a tool call ID can match. The gate is opt-in
(`require_lexical_overlap=True`) so existing lesson contracts are unchanged; it is enabled in
S12, S24 and the experiment runners where abstention is the stated goal.

## Remaining limitations

- This is a lexical baseline. No semantic similarity, no synonym handling, no cross-lingual
  retrieval quality claim. A Chinese query tokenizes to a single `\w+` run and will mostly
  miss; that is recorded, not hidden.
- Citation membership still does not prove entailment.
- The gate can only reject; it cannot recover a relevant chunk that shares no word.
