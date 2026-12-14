import argparse
from mini_langchain.retrieval.rag import fixed_rag, agentic_rag
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.models.config import live_model
from mini_langchain.core.messages import AIMessage, ToolCall
from s11_vectorstore.code import build_store

QUESTION = "Which similarity metric ranks vector store chunks?"
ANSWER = "Cosine similarity [retrieval#0]."

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--live",action="store_true")
    p.add_argument("--question",default=QUESTION)
    args = p.parse_args()
    if not args.live and args.question != QUESTION:
        p.error("custom questions require --live; fake responses are scripted")
    retriever = build_store().as_retriever(k=3,min_score=0.01,require_lexical_overlap=True)
    fixed = live_model() if args.live else FakeChatModel([ANSWER])
    agent = live_model() if args.live else FakeChatModel([
        AIMessage("",tool_calls=(ToolCall.create("search1","search_knowledge",{"query":args.question}),)),
        AIMessage(ANSWER)])
    print("mode:", "live model + lexical retrieval" if args.live else "scripted model + real lexical retrieval")
    for name,chain in [("fixed",fixed_rag(retriever,fixed)),("agentic",agentic_rag(retriever,agent))]:
        result = chain.invoke(args.question)
        print(name,result.answer,"citation membership:",result.citations_valid,
              "model calls:",result.model_calls,"retrieval calls:",result.retrieval_calls)
        print("evidence IDs:",[d["id"] for d in result.evidence])

if __name__ == "__main__":
    main()
