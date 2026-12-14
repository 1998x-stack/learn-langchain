from pathlib import Path
from tempfile import TemporaryDirectory
from mini_langchain.persistence.sqlite import SQLiteSaver
from mini_langchain.persistence.short_memory import ThreadChat,trim_history,extractive_summary
from mini_langchain.models.fake import FakeChatModel

def main():
    with TemporaryDirectory() as root:
        saver=SQLiteSaver(Path(root)/"chat.sqlite")
        model=FakeChatModel(["first reply","other thread","second reply"])
        chat=ThreadChat(model,saver,budget=3,counter=len)
        chat.invoke("a","first question")
        chat.invoke("b","private other question")
        chat.invoke("a","second question")
        history=saver.get("a").frame.state["messages"]
        window=trim_history(history,2,counter=len)
        print("stored messages:",len(history),"last model context:",len(model.calls[-1]))
        print("retained:",[m.content for m in window.messages])
        print("dropped preview:",extractive_summary(window.dropped))
        print("other thread:",[m.content for m in saver.get("b").frame.state["messages"]])

if __name__=="__main__":
    main()
