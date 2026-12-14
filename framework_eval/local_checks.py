"""Preserved deterministic graph and approval comparison helpers."""
from typing import TypedDict,Annotated
from tempfile import TemporaryDirectory
from pathlib import Path
import operator
from mini_langchain.agents import create_agent
from mini_langchain.graph import StateGraph,START,END
from mini_langchain.persistence import SQLiteSaver
from mini_langchain.core.messages import AIMessage,ToolCall
from mini_langchain.core.tools import tool as mini_tool

class TaskGraphState(TypedDict):
    numbers: list
    squares: Annotated[list, operator.add]
    total: int


def deterministic_mini():
    graph = (StateGraph(TaskGraphState)
             .add_node("dispatch", lambda s: {})
             .add_node("left", lambda s: {"squares": [n * n for n in s["numbers"][:2]]})
             .add_node("right", lambda s: {"squares": [n * n for n in s["numbers"][2:]]})
             .add_node("total", lambda s: {"total": sum(s["squares"])})
             .add_edge(START, "dispatch")
             .add_conditional_edges("dispatch", lambda s: ["left", "right"])
             .add_edge(["left", "right"], "total")
             .add_edge("total", END)
             .compile())
    steps = list(graph.stream_steps({"numbers": [2, 3, 4], "squares": []}))
    return {"supersteps": len(steps), "node_tasks": sum(len(s.tasks) for s in steps),
            "final_total": steps[-1].state["total"]}


def deterministic_official():
    from langgraph.graph import StateGraph as OGraph, START as OSTART, END as OEND

    builder = OGraph(TaskGraphState)
    builder.add_node("dispatch", lambda s: {})
    builder.add_node("left", lambda s: {"squares": [n * n for n in s["numbers"][:2]]})
    builder.add_node("right", lambda s: {"squares": [n * n for n in s["numbers"][2:]]})
    builder.add_node("total", lambda s: {"total": sum(s["squares"])})
    builder.add_edge(OSTART, "dispatch")
    builder.add_conditional_edges("dispatch", lambda s: ["left", "right"])
    builder.add_edge(["left", "right"], "total")
    builder.add_edge("total", OEND)
    graph = builder.compile()
    events = list(graph.stream({"numbers": [2, 3, 4], "squares": []}, stream_mode="debug"))
    tasks = sum(1 for event in events if event["type"] == "task")
    final = graph.invoke({"numbers": [2, 3, 4], "squares": []})
    return {"node_tasks": tasks, "final_total": final["total"],
            "note": "debug stream reports per-task events; no per-barrier event is exposed"}


def deterministic_approval():
    """An unapproved side effect must be zero under both frameworks."""
    effects = []

    def official():
        from langchain.agents import create_agent as official_create_agent
        from langchain_core.language_models.chat_models import BaseChatModel
        from langchain_core.messages import AIMessage as OAIMessage, HumanMessage as OHumanMessage
        from langchain_core.outputs import ChatGeneration, ChatResult
        from langchain_core.tools import tool as official_tool

        @official_tool
        def save_note(text: str) -> str:
            """Save an approved note."""
            effects.append(text)
            return "saved"

        class Scripted(BaseChatModel):
            index: int = 0

            @property
            def _llm_type(self):
                return "scripted"

            def bind_tools(self, tools, **kwargs):
                return self

            def _generate(self, messages, stop=None, run_manager=None, **kwargs):
                if any(m.type=="tool" for m in messages):
                    reply=OAIMessage(content="done")
                else:
                    reply = OAIMessage(content="", tool_calls=[
                        {"name": "save_note", "args": {"text": "approved"}, "id": "n1", "type": "tool_call"}])
                return ChatResult(generations=[ChatGeneration(message=reply)])

        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.types import Command
        graph = official_create_agent(Scripted(), tools=[save_note],
                                      interrupt_before=["tools"],
                                      checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "a"}}
        graph.invoke({"messages": [OHumanMessage("save a note")]}, config)
        before = len(effects)
        output=graph.invoke(Command(resume=True), config)
        if output["messages"][-1].content!="done" or graph.get_state(config).next:
            raise AssertionError("official approval did not complete")
        return before, len(effects)

    def mini():
        from mini_langchain.models.fake import FakeChatModel

        @mini_tool
        def save_note(text: str) -> str:
            """Save an approved note."""
            effects.append(text)
            return "saved"

        with TemporaryDirectory() as root:
            agent = create_agent(
                FakeChatModel([AIMessage("", tool_calls=(
                    ToolCall.create("n1", "save_note", {"text": "approved"}),)),
                    AIMessage("done")]),
                [save_note], checkpointer=SQLiteSaver(Path(root) / "cp.sqlite"),
                approval_tools=["save_note"])
            paused = agent.invoke("save a note", thread_id="a", user_id="eval")
            before = len(effects)
            resumed = agent.resume("a", user_id="eval", expected_version=paused.version,
                                   run_id=paused.run_id, decisions={"n1": "approve"})
            return before, len(effects), resumed.status

    effects.clear()
    official_before, official_after = official()
    effects.clear()
    mini_before, mini_after, mini_status = mini()
    if (mini_before,official_before,mini_after,official_after,mini_status)!=(0,0,1,1,"completed"):
        raise AssertionError("approval parity invariant failed")
    return {
        "mini": {"effects_before_approval": mini_before, "effects_after_approval": mini_after,
                 "final_status": mini_status},
        "official": {"effects_before_approval": official_before,
                     "effects_after_resume": official_after},
        "unapproved_effects": {"mini": mini_before, "official": official_before},
    }


# --------------------------------------------------------------------------- #
# aggregation
# --------------------------------------------------------------------------- #
