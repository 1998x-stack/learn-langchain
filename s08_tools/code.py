import json
from mini_langchain.core.tools import tool, ToolRegistry
from mini_langchain.core.messages import ToolCall

@tool
def multiply(a: int, b: int = 2) -> int:
    """Multiply two integers."""
    return a * b

def main():
    registry = ToolRegistry([multiply])
    print(json.dumps(registry.schemas(), indent=2))
    print(registry.execute(ToolCall.create("call_1", "multiply", {"a": 6, "b": 7})))
    print(registry.execute(ToolCall.create("call_2", "multiply", {"a": "6"})))

if __name__ == "__main__":
    main()
