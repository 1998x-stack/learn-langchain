import argparse
from mini_langchain.agents.loop import AgentExecutor
from mini_langchain.core.messages import AIMessage, ToolCall
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.models.config import live_model
from s08_tools.code import multiply

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    model = live_model() if args.live else FakeChatModel([
        AIMessage("", tool_calls=(ToolCall.create("call_1", "multiply", {"a": 6, "b": 7}),)),
        AIMessage("6 × 7 = 42", finish_reason="stop"),
    ])
    result = AgentExecutor(model, [multiply]).invoke("Use the multiply tool to calculate 6 times 7.")
    print("mode:", "live" if args.live else "fake (scripted; tool really executed)")
    for m in result.messages:
        print(m.role, m.content, getattr(m, "tool_call_id", ""))
    print("model calls:", result.model_calls, "tool calls:", result.tool_calls)

if __name__ == "__main__":
    main()
