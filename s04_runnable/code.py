from mini_langchain.core.runnable import RunnableLambda
from mini_langchain.models.fake import FakeChatModel

def main():
    square = RunnableLambda(lambda x: x*x)
    print("square:", square.invoke(5))
    model = FakeChatModel(["scripted reply"])
    print("fake:", model.invoke("hello").content)

if __name__ == "__main__":
    main()
