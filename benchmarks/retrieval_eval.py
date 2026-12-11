"""Compute source-level retrieval metrics from actual local rankings."""
import json
from s10_documents.code import ROOT
from s11_vectorstore.code import build_store

def evaluate(chunk_size,overlap,k,min_score=0.01):
    cases = json.loads((ROOT/"queries.json").read_text(encoding="utf-8"))
    store = build_store(chunk_size,overlap)
    recalls, reciprocal, hits, negatives = [],[],[],[]
    rows = []
    for case in cases:
        docs = store.similarity_search(case["query"],k,min_score=min_score)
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
            "positive_queries":len(recalls),"negative_queries":len(negatives),
            "recall_at_k":avg(recalls),"mrr_at_k":avg(reciprocal),"hit_rate_at_k":avg(hits),
            "negative_empty_rate":avg(negatives),"queries":rows}

def main():
    for size,overlap in [(100,20),(180,30),(280,40)]:
        for k in (1,3,5):
            print(json.dumps(evaluate(size,overlap,k),ensure_ascii=False))

if __name__ == "__main__":
    main()
