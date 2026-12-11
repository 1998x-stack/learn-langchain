from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.output_parsers import StrOutputParser
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from s11_vectorstore.official import OfficialHashEmbeddings
from s10_documents.code import load_corpus

if __name__ == "__main__":
    store = InMemoryVectorStore(OfficialHashEmbeddings())
    store.add_documents([Document(id=d.id,page_content=d.page_content,metadata=d.metadata) for d in load_corpus()])
    retriever = store.as_retriever(search_kwargs={"k":2})
    chain = {"context":retriever | RunnableLambda(lambda docs:"\n".join(d.page_content for d in docs)),
             "question":RunnablePassthrough()} | ChatPromptTemplate.from_template(
                 "Evidence: {context}\nQuestion: {question}") | FakeListChatModel(
                     responses=["Cosine similarity (scripted)"]) | StrOutputParser()
    print(chain.invoke("cosine similarity"))
