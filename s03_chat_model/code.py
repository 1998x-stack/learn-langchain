"""S03: replace the provider without rewriting application logic."""
import argparse
from mini_langchain.core.messages import SystemMessage, HumanMessage
from mini_langchain.models.base import BaseChatModel
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.models.config import live_model

def application(model: BaseChatModel):
    return model.invoke([SystemMessage("Be concise."), HumanMessage("What is a runnable?")])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    model = live_model() if args.live else FakeChatModel(["A runnable is a composable execution unit."])
    result = application(model)
    print("mode:", "live" if args.live else "fake (scripted)")
    print(result.content)
    print("usage:", result.usage)

if __name__ == "__main__":
    main()
