import asyncio
from mini_langchain.core.runnable import RunnableLambda, RunnableGenerator
from mini_langchain.core.parsers import StrOutputParser

def words(chunks):
    for text in chunks:
        yield from text.split(" ")

async def awords(chunks):
    async for text in chunks:
        for word in text.split(" "):
            yield word

async def run():
    square = RunnableLambda(lambda x: x*x)
    print("batch:", square.batch([1, 2, 3], {"max_concurrency": 2}))
    print("abatch:", await square.abatch([1, 2, 3], {"max_concurrency": 2}))
    chain = RunnableGenerator(words, awords) | StrOutputParser()
    print("stream:", list(chain.stream("one two three")))
    print("astream:", [chunk async for chunk in chain.astream("one two three")])

if __name__ == "__main__":
    asyncio.run(run())
