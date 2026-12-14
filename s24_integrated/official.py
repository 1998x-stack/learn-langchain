"""Compare the retrieval branch composition using official LCEL."""
from langchain_core.runnables import RunnableLambda,RunnableParallel
from s11_vectorstore.code import build_store

def run():
    store=build_store()
    chain=RunnableParallel(primary=RunnableLambda(lambda _:store.similarity_search("cosine similarity vector store",3)),
                           alternate=RunnableLambda(lambda _:store.similarity_search("similarity metric ranks chunks",3)))
    return {key:[d.id for d in docs] for key,docs in chain.invoke(None).items()}

if __name__=="__main__":
    print(run())
