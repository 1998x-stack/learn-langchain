"""Official primitives + explicit loop; create_agent is studied in Phase 7."""
from langchain_core.messages import HumanMessage, AIMessage
from s08_tools.official import multiply

def run():
    messages = [HumanMessage(content="Use multiply for 6 times 7.")]
    # Scripted model turns; only the tool is executed for real.
    messages.append(AIMessage(content="", tool_calls=[
        {"name":"multiply", "args":{"a":6,"b":7}, "id":"call_1", "type":"tool_call"}]))
    for call in messages[-1].tool_calls:
        messages.append(multiply.invoke(call))
    messages.append(AIMessage(content="6 × 7 = 42"))
    return messages

if __name__ == "__main__":
    for m in run():
        print(m.type, m.content)
