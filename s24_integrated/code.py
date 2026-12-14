"""Offline by default; explicit live CLI never automatically approves a tool."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from mini_langchain.research import ResearchAgent
from mini_langchain.observability import TraceRecorder
from mini_langchain.persistence import SQLiteSaver,SQLiteStore
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import AIMessage,ToolCall
from s11_vectorstore.code import build_store

QUESTION="Which similarity metric ranks vector store chunks? Save a short research note."
ANSWER="Cosine similarity [retrieval#0]."

def build(root,model,recorder):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    store=SQLiteStore(root/"memory.sqlite")
    saver=SQLiteSaver(root/"checkpoint.sqlite")
    return ResearchAgent(model,build_store().as_retriever(k=3,min_score=.01,require_lexical_overlap=True),
                         saver=saver,store=store,user_id="demo",recorder=recorder)

def scripted_start():
    return FakeChatModel([
        AIMessage("",tool_calls=(ToolCall.create("search1","search_sources",
            {"query":"cosine similarity vector store","alternate_query":"similarity metric ranks chunks"}),)),
        AIMessage("",tool_calls=(ToolCall.create("note1","save_research_note",
            {"text":"Cosine similarity ranks vector store chunks."}),))])

def scripted_finish():
    return FakeChatModel([json.dumps({"answer":ANSWER,"status":"answered"})])

def experiment(root,decision):
    first=TraceRecorder()
    agent=build(root,scripted_start(),first)
    agent.store.put(("demo","preferences"),"style",{"style":"concise"})
    paused,_=agent.invoke(QUESTION,thread_id="research")
    notes_before=len(agent.store.search(("demo","research_notes")))
    second=TraceRecorder()
    agent=build(root,scripted_finish(),second)
    still,_=agent.resume("research")
    done,report=agent.resume("research",expected_version=still.version,run_id=still.run_id,
                            decisions={"note1":decision})
    history=agent.saver.history("research")
    return {"mode":"fixture","decision":decision,"pause_status":paused.status,
        "reopened_status":still.status,"final_status":done.status,
        "notes_before":notes_before,"notes_after":len(agent.store.search(("demo","research_notes"))),
        "model_calls":done.model_calls,"tool_calls":done.tool_calls,
        "citations":list(report.citations),"evidence_ids":[d["id"] for d in report.evidence],
        "report_status":report.status,"checkpoint_versions":[c.version for c in history],
        "trace_segments":[first.summary(),second.summary()]},first.rows()+second.rows()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true")
    p.add_argument("--db-dir")
    p.add_argument("--question",default=QUESTION)
    p.add_argument("--resume",action="store_true")
    args=p.parse_args()
    if not args.live:
        for decision in ("approve","reject"):
            with TemporaryDirectory() as root:
                result,_=experiment(root,decision)
                print(json.dumps(result))
        return
    if not args.db_dir:
        p.error("--live requires a private --db-dir")
    from mini_langchain.models.config import live_model
    agent=build(args.db_dir,live_model(),TraceRecorder("live"))
    run,report=agent.resume("research") if args.resume else agent.invoke(args.question,thread_id="research")
    while run.status=="interrupted":
        print("Review exact tool requests:",json.dumps(run.approval_requests,ensure_ascii=False))
        decisions={}
        for call in run.approval_requests:
            choice=input(f"{call['id']} approve/reject (anything else exits without deciding): ")
            if choice not in ("approve","reject"):
                return
            decisions[call["id"]]=choice
        run,report=agent.resume("research",expected_version=run.version,run_id=run.run_id,decisions=decisions)
    print(report.answer)
    print("Evidence:",report.citations)
    print("Trace summary:",agent.recorder.summary())

if __name__=="__main__":
    main()
