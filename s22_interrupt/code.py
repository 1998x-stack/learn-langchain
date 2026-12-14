from pathlib import Path
from tempfile import TemporaryDirectory
from mini_langchain.agents import create_agent
from mini_langchain.agents.structured import ToolStrategy
from mini_langchain.core.messages import AIMessage,ToolCall
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.persistence import SQLiteSaver
from mini_langchain.persistence.effects import IdempotentCounter
from mini_langchain.core.tools import tool

def experiment(root,decision):
    checkpoint=Path(root)/"cp.sqlite"
    effects=Path(root)/"effects.sqlite"
    def build(model):
        counter=IdempotentCounter(effects)
        @tool
        def increment(delta:int):
            """Increment the local demo counter once."""
            return counter.apply("demo-operation",delta)
        return create_agent(model,[increment],checkpointer=SQLiteSaver(checkpoint),
                            approval_tools=["increment"],response_format=ToolStrategy({"total":int})),counter
    agent,counter=build(FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("c1","increment",{"delta":7}),))]))
    paused=agent.invoke("increment",thread_id="demo",user_id="demo")
    before=counter.value()
    # Recreate harness, model, database connections. No model call is replayed at review.
    agent,counter=build(FakeChatModel([AIMessage("",tool_calls=(ToolCall.create(
        "out","submit_structured_response",{"total":7 if decision=="approve" else 0}),))]))
    still=agent.resume("demo",user_id="demo")
    done=agent.resume("demo",user_id="demo",expected_version=still.version,run_id=still.run_id,
                      decisions={"c1":decision})
    return {"decision":decision,"pause_status":paused.status,"pause_version":paused.version,
            "reopened_status":still.status,"effect_before_approval":before,
            "effect_after_resume":counter.value(),"receipts":counter.receipt_count(),
            "final_status":done.status,"model_calls":done.model_calls,"tool_calls":done.tool_calls,
            "structured_response":done.structured_response}

if __name__=="__main__":
    import json
    for decision in ("approve","reject"):
        with TemporaryDirectory() as root:
            print(json.dumps(experiment(root,decision)))
