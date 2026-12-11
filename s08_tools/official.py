from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool

@tool
def multiply(a: int, b: int = 2) -> int:
    """Multiply two integers."""
    return a * b

if __name__ == "__main__":
    print(convert_to_openai_tool(multiply))
    print(multiply.invoke({"a":6,"b":7}))
