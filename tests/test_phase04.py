import unittest
from mini_langchain.retrieval.documents import Document
from mini_langchain.retrieval.splitters import TextSplitter
from mini_langchain.retrieval.embeddings import HashEmbeddings
from mini_langchain.retrieval.vectorstores import InMemoryVectorStore
from mini_langchain.retrieval.rag import fixed_rag, agentic_rag, check_citations
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import AIMessage, ToolCall
from s10_documents.code import load_corpus
from s11_vectorstore.code import build_store
from s12_retrieval.code import QUESTION, ANSWER
from benchmarks.retrieval_eval import evaluate

class RetrievalTests(unittest.TestCase):
    def test_offsets_and_overlap(self):
        doc=Document("abcdefghijk",{"source":"a","nested":{"x":1}},"a")
        chunks=TextSplitter(5,2).split_documents([doc])
        self.assertEqual([c.id for c in chunks],["a#0","a#3","a#6"])
        for c in chunks:
            self.assertEqual(c.page_content,doc.page_content[c.metadata["start_index"]:c.metadata["end_index"]])
        chunks[0].metadata["nested"]["x"]=2
        self.assertEqual(doc.metadata["nested"]["x"],1)
        self.assertEqual(chunks[1].metadata["nested"]["x"],1)
        self.assertEqual(TextSplitter(5,2).split_documents([Document("   ",{},"blank")]),[])
        with self.assertRaises(ValueError):
            TextSplitter(5,5)
        with self.assertRaises(ValueError):
            TextSplitter().split_documents([doc,doc])

    def test_embedding_stability(self):
        a=HashEmbeddings(64)
        self.assertEqual(a.embed_query("Vector STORE"),HashEmbeddings(64).embed_query("vector store"))
        self.assertAlmostEqual(sum(x*x for x in a.embed_query("a b b")),1)
        self.assertEqual(a.embed_query("!"),[0]*64)

    def test_ranking_filter_and_isolation(self):
        store=InMemoryVectorStore(HashEmbeddings())
        docs=[Document("cosine vector",{"topic":"a"},"a"),Document("cosine",{"topic":"b"},"b")]
        store.add_documents(docs)
        hits=store.similarity_search_with_score("cosine vector",2)
        self.assertEqual([d.id for d,s in hits],["a","b"])
        self.assertAlmostEqual(hits[0][1],1)
        self.assertEqual([d.id for d in store.similarity_search("cosine",metadata_filter={"topic":"a"})],["a"])
        hits[0][0].metadata["topic"]="mutated"
        self.assertEqual(store.similarity_search("cosine vector",1)[0].metadata["topic"],"a")
        self.assertEqual(store.similarity_search("!!!"),[])
        self.assertEqual(store.similarity_search("cosine",metadata_filter={"missing":None}),[])
        with self.assertRaises(ValueError):
            store.add_documents(docs)

    def test_atomic_bad_embedding(self):
        class Bad:
            def embed_documents(self,texts): return [[1,2],[1]]
            def embed_query(self,text): return [1,2]
        store=InMemoryVectorStore(Bad())
        with self.assertRaises(ValueError):
            store.add_documents([Document("a",{},"a"),Document("b",{},"b")])
        self.assertEqual(store.similarity_search("a"),[])

    def test_fixed_and_agentic(self):
        retriever=build_store().as_retriever(k=3,min_score=.01)
        fixed=fixed_rag(retriever,FakeChatModel([ANSWER])).invoke(QUESTION)
        agent=agentic_rag(retriever,FakeChatModel([
            AIMessage("",tool_calls=(ToolCall.create("c1","search_knowledge",{"query":QUESTION}),)),
            AIMessage(ANSWER)])).invoke(QUESTION)
        self.assertTrue(fixed.citations_valid)
        self.assertTrue(agent.citations_valid)
        self.assertEqual(fixed.evidence,agent.evidence)
        self.assertEqual((fixed.model_calls,agent.model_calls),(1,2))
        self.assertEqual((fixed.retrieval_calls,agent.retrieval_calls),(1,1))
        invalid=agentic_rag(retriever,FakeChatModel([ANSWER])).invoke(QUESTION)
        self.assertFalse(invalid.citations_valid)
        nohit=fixed_rag(build_store().as_retriever(metadata_filter={"topic":"missing"}),FakeChatModel([])).invoke(QUESTION)
        self.assertEqual((nohit.answer,nohit.model_calls),("INSUFFICIENT_EVIDENCE",0))
        self.assertTrue(nohit.citations_valid)
        self.assertFalse(check_citations("fabricated [unknown#0]",fixed.evidence)[1])

    def test_eval_contract(self):
        self.assertEqual(len(load_corpus()),8)
        one,three=evaluate(180,30,1),evaluate(180,30,3)
        self.assertEqual(one["positive_queries"],9)
        self.assertEqual(one["negative_queries"],1)
        self.assertGreaterEqual(three["recall_at_k"],one["recall_at_k"])
        self.assertGreater(three["recall_at_k"],0.5)
