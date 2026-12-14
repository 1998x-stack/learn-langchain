import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from mini_langchain.agents import create_agent
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import AIMessage, ToolCall
from mini_langchain.core.tools import tool
from mini_langchain.persistence import SQLiteSaver
from mini_langchain.retrieval.documents import Document
from mini_langchain.retrieval.vectorstores import InMemoryVectorStore
from mini_langchain.models.transport import ProviderError
from scripts.eval_support import RequestBudget,BudgetExhausted
from scripts.run_framework_evaluation import (Meter,evaluate_answer,rag_success,agent_success,aggregate,tool_accuracy,TASKS_FILE)

class SecondPass(unittest.TestCase):
    def test_abort_status_survives_reopen(self):
        @tool
        def act(x:int):
            """Local operation, never executed."""
            raise AssertionError("unapproved effect")
        with TemporaryDirectory() as root:
            path=Path(root)/"cp.sqlite"
            agent=create_agent(FakeChatModel([AIMessage("",tool_calls=(ToolCall.create("c","act",{"x":1}),))]),
                [act],approval_tools=["act"],checkpointer=SQLiteSaver(path))
            pending=agent.invoke("q",thread_id="t")
            aborted=agent.abort("t",expected_version=pending.version)
            reopened=create_agent(FakeChatModel(["new"]),[act],approval_tools=["act"],checkpointer=SQLiteSaver(path))
            result=reopened.resume("t")
            self.assertEqual(result.status,"aborted")
            self.assertIsNone(result.answer)
            self.assertEqual(reopened.abort("t",expected_version=aborted.version).status,"aborted")
            self.assertEqual(reopened.invoke("new question",thread_id="t").answer,"new")

    def test_filter_before_top_k_and_isolation(self):
        class Emb:
            def embed_documents(self,texts):
                return [[1,0],[.8,.6]]
            def embed_query(self,text):
                return [1,0]
        store=InMemoryVectorStore(Emb())
        store.add_documents([Document("unrelated",{},"collision"),Document("query",{},"relevant")])
        self.assertEqual(store.similarity_search("query",1)[0].id,"collision")
        self.assertEqual(store.as_retriever(k=1,require_lexical_overlap=True).invoke("query")[0].id,"relevant")
        def predicate(doc):
            doc.metadata["changed"]=True
            return True
        self.assertEqual(store.similarity_search("query",1,document_filter=predicate)[0].metadata,{})

    def test_budget_counts_failures_and_concurrency(self):
        budget=RequestBudget(3)
        meter=Meter("x",budget=budget,request_limit=3)
        def fail(*args):
            raise ProviderError("fixture",503)
        for _ in range(3):
            with self.assertRaises(ProviderError):
                meter.request("url",{}, {},1,transport=fail)
        with self.assertRaises(BudgetExhausted):
            meter.request("url",{}, {},1,transport=fail)
        self.assertEqual((budget.used,meter.http_requests,meter.failed_http_requests,meter.model_calls),(3,3,3,0))
        other=RequestBudget(2)
        def attempt(_):
            try:
                other.reserve()
                return True
            except BudgetExhausted:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(20))),2)

    def test_scoring_rejects_false_positive(self):
        tasks={t["task_id"]:t for t in json.loads(TASKS_FILE.read_text())["tasks"]}
        multi=tasks["t04_multi_tool"]
        self.assertFalse(evaluate_answer(multi,"5",None)["success"])
        self.assertTrue(evaluate_answer(multi,"5 and 20",None)["success"])
        self.assertFalse(evaluate_answer(tasks["t01_basic_answer"],"151",None)["success"])
        evidence={"retrieval#0":{"source":"retrieval"},"wrong#0":{"source":"wrong"}}
        rag=tasks["t06_rag_citation"]
        self.assertFalse(rag_success(rag,"Euclidean distance [retrieval#0]",["retrieval#0"],True,evidence))
        self.assertFalse(rag_success(rag,"Cosine similarity [wrong#0]",["wrong#0"],True,evidence))
        self.assertTrue(rag_success(rag,"Cosine similarity [retrieval#0]",["retrieval#0"],True,evidence))
        self.assertFalse(rag_success(tasks["t07_negative_abstain"],"maybe no answer",[],True,{}))

    def test_metrics_exclude_skips_but_keep_errors(self):
        tasks=json.loads(TASKS_FILE.read_text())["tasks"]
        task=tasks[2]
        rows=[{"framework":"mini","task_id":task["task_id"],"status":"passed","success":True,"tool_requests":["add"],"tool_arguments_ok":True},
              {"framework":"mini","task_id":task["task_id"],"status":"error","error_category":"x"},
              {"framework":"mini","task_id":task["task_id"],"status":"skipped"}]
        result=aggregate(rows)["mini"]
        self.assertEqual((result["attempted"],result["skipped"],result["success_rate"]),(2,1,.5))
        acc=tool_accuracy(rows,tasks)["mini"]
        self.assertEqual((acc["correct_tool_selection_rate"],acc["tool_argument_accuracy"]),(.5,.5))
        meter=Meter("x")
        meter.model_call(1,None,["add"])
        self.assertFalse(agent_success(task,meter))
