"""Compute source-level retrieval metrics from actual local rankings.

Two policies are reported separately so the comparison is auditable:

* ``min_score`` only - pure cosine threshold over hashed bag-of-words vectors.
* ``require_lexical_overlap`` - additionally drop candidates that share no
  alphanumeric word with the query. Hashed vectors can collide, so a positive
  cosine does not prove that the query and the chunk share any word.
"""
import argparse
import json
from s10_documents.code import ROOT
from s11_vectorstore.code import build_store
from mini_langchain.retrieval.retrievers import VectorStoreRetriever

def evaluate(chunk_size, overlap, k, min_score=0.01, require_lexical_overlap=False):
    cases = json.loads((ROOT/"queries.json").read_text(encoding="utf-8"))
    store = build_store(chunk_size, overlap)
    retriever = VectorStoreRetriever(store, k=k, min_score=min_score,
                                     require_lexical_overlap=require_lexical_overlap)
    recalls, reciprocal, hits, negatives = [],[],[],[]
    rows = []
    for case in cases:
        docs = retriever.invoke(case["query"])
        ranked = [d.metadata["parent_id"] for d in docs]
        relevant = set(case["relevant"])
        if relevant:
            recalls.append(len(set(ranked)&relevant)/len(relevant))
            rank = next((i for i,source in enumerate(ranked,1) if source in relevant),None)
            reciprocal.append(1/rank if rank else 0.0)
            hits.append(float(rank is not None))
        else:
            negatives.append(float(not ranked))
        rows.append({"query":case["query"],"relevant":case["relevant"],"ranked_sources":ranked})
    avg = lambda a: round(sum(a)/len(a),6)
    return {"chunk_size":chunk_size,"overlap":overlap,"k":k,"min_score":min_score,
            "require_lexical_overlap":require_lexical_overlap,
            "positive_queries":len(recalls),"negative_queries":len(negatives),
            "recall_at_k":avg(recalls),"mrr_at_k":avg(reciprocal),"hit_rate_at_k":avg(hits),
            "negative_empty_rate":avg(negatives),"queries":rows}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", choices=("both","off","on"), default="both")
    args = parser.parse_args()
    policies = {"both": (False, True), "off": (False,), "on": (True,)}[args.gate]
    for size,overlap in [(100,20),(180,30),(280,40)]:
        for k in (1,3,5):
            for gate in policies:
                print(json.dumps(evaluate(size,overlap,k,require_lexical_overlap=gate),
                                 ensure_ascii=False))

if __name__ == "__main__":
    main()
