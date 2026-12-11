"""S02: canonical messages and wire conversion."""
from mini_langchain.core.messages import SystemMessage, HumanMessage, AIMessage, to_wire, from_wire

def main():
    for message in [SystemMessage("Be concise."), HumanMessage("Hello"), AIMessage("Hi")]:
        wire = to_wire(message)
        assert from_wire(wire) == message
        print(type(message).__name__, "->", wire)

if __name__ == "__main__":
    main()
