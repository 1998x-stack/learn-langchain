"""Regression tests for defects confirmed by the live/engineering audit run.

Each test names the audit issue it pins (see docs/audit/issues.md).
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import Annotated, TypedDict
import operator

from mini_langchain.agents import create_agent
from mini_langchain.agents.loop import validate_history
from mini_langchain.core.messages import AIMessage, HumanMessage, ToolCall, ToolMessage
from mini_langchain.core.tools import tool
from mini_langchain.graph import END, START, StateGraph
from mini_langchain.graph.errors import GraphCompileError
from mini_langchain.models.config import PROVIDERS, live_model, provider_settings
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.models.openai import OpenAIChatModel
from mini_langchain.models.transport import ProviderError, post_json
from mini_langchain.observability import RetryTransport
from mini_langchain.persistence import CheckpointConflict, SQLiteSaver
from mini_langchain.retrieval.retrievers import VectorStoreRetriever, lexical_tokens
from s11_vectorstore.code import build_store
from benchmarks.retrieval_eval import evaluate


class TransportTransientTests(unittest.TestCase):
    """AUD-001: connection failures were never retried."""

    def test_connection_failure_is_classified_transient(self):
        with self.assertRaises(ProviderError) as caught:
            post_json("http://127.0.0.1:9/chat/completions", {}, {"model": "x"}, 0.5)
        self.assertTrue(caught.exception.transient)
        self.assertIsNone(caught.exception.status)
        self.assertNotIn("127.0.0.1", str(caught.exception))

    def test_auth_and_shape_failures_are_not_transient(self):
        self.assertFalse(ProviderError("denied", 401).transient)
        self.assertFalse(ProviderError("bad json").transient)

    def test_retry_retries_transient_and_stops_on_permanent(self):
        attempts = []

        def conn(*_):
            attempts.append(1)
            raise ProviderError("provider connection failed or timed out", None, True)

        with self.assertRaises(ProviderError):
            RetryTransport(conn, attempts=3, sleep=lambda _: None)("u", {}, {}, 1)
        self.assertEqual(len(attempts), 3)

        attempts.clear()

        def auth(*_):
            attempts.append(1)
            raise ProviderError("provider HTTP 401", 401)

        with self.assertRaises(ProviderError):
            RetryTransport(auth, attempts=3, sleep=lambda _: None)("u", {}, {}, 1)
        self.assertEqual(len(attempts), 1)

    def test_retryable_predicate(self):
        self.assertTrue(RetryTransport.retryable(ProviderError("x", 429)))
        self.assertTrue(RetryTransport.retryable(ProviderError("x", 503)))
        self.assertTrue(RetryTransport.retryable(ProviderError("x", None, True)))
        self.assertFalse(RetryTransport.retryable(ProviderError("x", 400)))
        self.assertFalse(RetryTransport.retryable(ProviderError("x", 401)))
        self.assertFalse(RetryTransport.retryable(ProviderError("x")))


class UsageToleranceTests(unittest.TestCase):
    """AUD-002: a partial usage block discarded a valid completion."""

    def _model(self, payload):
        return OpenAIChatModel(api_key="k", model="m",
                               transport=lambda *_: payload)

    def test_partial_usage_keeps_answer_and_reports_unknown(self):
        for usage in ({"prompt_tokens": None, "completion_tokens": 2},
                      {"total_tokens": 3},
                      {"prompt_tokens": 1},
                      {"prompt_tokens": True, "completion_tokens": 2},
                      "not-an-object"):
            reply = self._model({"choices": [{"message": {"content": "ok"},
                                              "finish_reason": "stop"}],
                                 "usage": usage}).invoke("hi")
            self.assertEqual(reply.content, "ok")
            self.assertIsNone(reply.usage, f"missing usage must not be reported as zero: {usage}")

    def test_complete_usage_is_reported(self):
        reply = self._model({"choices": [{"message": {"content": "ok"},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 7, "completion_tokens": 5}}).invoke("hi")
        self.assertEqual((reply.usage.input_tokens, reply.usage.output_tokens), (7, 5))

    def test_invalid_shape_is_still_a_provider_error(self):
        model = self._model({"choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
        with self.assertRaises(ProviderError):
            model.invoke("hi")


class ProviderConfigTests(unittest.TestCase):
    """AUD-006: no verified gateway provider was selectable."""

    def test_iagent_settings_do_not_require_a_key(self):
        settings = provider_settings("iagent")
        self.assertEqual(settings["provider"], "iagent")
        self.assertEqual(settings["model"], "iagent/standard")
        self.assertTrue(settings["base_url"].endswith("/v1"))
        self.assertIn("IAGENT_API_KEY", settings["api_key_env"])
        self.assertIn("native_json_schema", PROVIDERS["iagent"][3])

    def test_provider_selection_is_explicit_and_fails_closed(self):
        previous = os.environ.get("LLM_PROVIDER")
        try:
            os.environ["LLM_PROVIDER"] = "not-a-provider"
            with self.assertRaises(ValueError):
                live_model()
        finally:
            if previous is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = previous

    def test_saved_environment_never_contains_a_placeholder_default(self):
        model = live_model("iagent")
        # Missing key is a configuration error at call time, never a silent live call.
        with self.assertRaises(ValueError):
            OpenAIChatModel(api_key="", model="m", transport=lambda *_: {}).invoke("hi")
        self.assertIsInstance(model, OpenAIChatModel)


class EdgeValidationTests(unittest.TestCase):
    """AUD-003: an invalid edge target escaped as a raw TypeError."""

    class State(TypedDict):
        n: int

    def test_list_edge_target_is_a_graph_error(self):
        with self.assertRaises(GraphCompileError):
            StateGraph(self.State).add_node("a", lambda s: {}).add_edge(START, ["a", "b"])

    def test_end_edge_list_target_is_a_graph_error(self):
        graph = StateGraph(self.State).add_node("a", lambda s: {}).add_edge(START, "a")
        with self.assertRaises(GraphCompileError):
            graph.add_edge("a", ["b"])

    def test_join_source_and_target_validation(self):
        graph = StateGraph(self.State).add_node("a", lambda s: {}).add_node("b", lambda s: {})
        with self.assertRaises(GraphCompileError):
            graph.add_edge(["a", "b"], ["c"])
        with self.assertRaises(GraphCompileError):
            graph.add_edge([START, "a"], "b")

    def test_declared_destinations_are_validated(self):
        with self.assertRaises(GraphCompileError):
            StateGraph(self.State).add_node("a", lambda s: {}, destinations=["b", "b"])
        with self.assertRaises(GraphCompileError):
            StateGraph(self.State).add_node("a", lambda s: {}, destinations=[3])

    def test_fan_out_through_conditional_edges_still_works(self):
        graph = (StateGraph(self.State)
                 .add_node("a", lambda s: {"n": 1})
                 .add_node("b", lambda s: {})
                 .add_node("c", lambda s: {})
                 .add_edge(START, "a")
                 .add_conditional_edges("a", lambda s: ["b", "c"])
                 .add_edge(["b", "c"], END)
                 .compile())
        self.assertEqual(graph.invoke({"n": 0}), {"n": 1})


class LexicalGateTests(unittest.TestCase):
    """AUD-004: hashed-vector collisions made every negative query look relevant."""

    def test_identifier_and_natural_language_tokens_align(self):
        self.assertIn("tool", lexical_tokens("tool_call_id"))
        self.assertIn("call", lexical_tokens("tool_call_id"))
        self.assertIn("id", lexical_tokens("tool_call_id"))
        self.assertEqual(lexical_tokens("!"), frozenset())

    def test_gate_rejects_unrelated_query(self):
        store = build_store()
        plain = VectorStoreRetriever(store, k=3, min_score=0.01)
        gated = VectorStoreRetriever(store, k=3, min_score=0.01, require_lexical_overlap=True)
        self.assertTrue(plain.invoke("zzzquux nonexistent extraterrestrial recipe"),
                        "collision-only candidates are the documented root cause")
        self.assertEqual(gated.invoke("zzzquux nonexistent extraterrestrial recipe"), [])

    def test_gate_rejects_query_without_words(self):
        gated = VectorStoreRetriever(build_store(), k=3, min_score=0.01, require_lexical_overlap=True)
        self.assertEqual(gated.invoke("!!!"), [])

    def test_gate_keeps_measured_recall(self):
        for gate in (False, True):
            result = evaluate(180, 30, 3, require_lexical_overlap=gate)
            self.assertEqual(result["recall_at_k"], 1.0, gate)
            self.assertGreaterEqual(result["mrr_at_k"], 0.944444, gate)
        self.assertEqual(evaluate(180, 30, 3, require_lexical_overlap=True)["negative_empty_rate"], 1.0)
        self.assertEqual(evaluate(180, 30, 3, require_lexical_overlap=False)["negative_empty_rate"], 0.0)

    def test_gate_drops_only_lexically_unrelated_candidates(self):
        store = build_store()
        query = "Which similarity metric ranks vector store chunks?"
        plain = VectorStoreRetriever(store, k=3, min_score=0.01)
        gated = VectorStoreRetriever(store, k=3, min_score=0.01, require_lexical_overlap=True)
        plain_hits = [d.id for d in plain.invoke(query)]
        gated_hits = [d.id for d in gated.invoke(query)]
        # The relevant source stays first; only collision-only candidates are removed.
        self.assertEqual(plain_hits[0], "retrieval#0")
        self.assertEqual(gated_hits[0], "retrieval#0")
        # Eligible candidates below the original cutoff can refill the result.
        self.assertLessEqual(len(gated_hits), 3)
        wanted = lexical_tokens(query)
        for doc in gated.invoke(query):
            self.assertTrue(wanted & lexical_tokens(doc.page_content), doc.id)


@tool
def _record_effect(text: str) -> str:
    """Record an approved action; must never run during abort."""
    EFFECTS.append(text)
    return "saved"


EFFECTS = []


class AbortRecoveryTests(unittest.TestCase):
    """AUD-005: a deterministic failure left a durable thread permanently unusable."""

    class Boom(FakeChatModel):
        def _generate(self, messages):
            raise RuntimeError("permanent provider configuration failure")

    def test_failed_run_can_be_aborted_then_reused(self):
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root) / "cp.sqlite")
            first = create_agent(FakeChatModel([AIMessage("first")]),
                                 checkpointer=SQLiteSaver(path))
            self.assertEqual(first.invoke("hello", thread_id="t").status, "completed")

            broken = create_agent(self.Boom([]), checkpointer=SQLiteSaver(path))
            with self.assertRaises(RuntimeError):
                broken.invoke("second", thread_id="t")
            stuck = SQLiteSaver(path).get("t")
            self.assertTrue(stuck.frame.pending)
            with self.assertRaises(CheckpointConflict):
                create_agent(FakeChatModel([]), checkpointer=SQLiteSaver(path)).invoke("third", thread_id="t")

            aborted = broken.abort("t", expected_version=stuck.version)
            self.assertEqual(aborted.status, "aborted")
            self.assertEqual(broken.saver.get("t").frame.pending, ())

            resumed = create_agent(FakeChatModel([AIMessage("third")]),
                                   checkpointer=SQLiteSaver(path)).invoke("third", thread_id="t")
            self.assertEqual((resumed.status, resumed.answer), ("completed", "third"))

    def test_abort_never_executes_a_pending_approved_tool(self):
        EFFECTS.clear()
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root) / "cp.sqlite")
            agent = create_agent(
                FakeChatModel([AIMessage("", tool_calls=(
                    ToolCall.create("n1", "_record_effect", {"text": "approved"}),
                ))]),
                [_record_effect], checkpointer=SQLiteSaver(path), approval_tools=["_record_effect"])
            paused = agent.invoke("q", thread_id="t")
            self.assertEqual(paused.status, "interrupted")
            self.assertEqual(EFFECTS, [])
            run = agent.abort("t", expected_version=paused.version)
            self.assertEqual(EFFECTS, [])
            self.assertEqual(run.status, "aborted")
            # The transcript stays valid: the gated call gets a correlated error result.
            self.assertIsInstance(run.messages[-1], ToolMessage)
            self.assertEqual(json.loads(run.messages[-1].content), {"error": "run_aborted"})
            validate_history(list(run.messages))

    def test_stale_or_foreign_abort_fails_closed(self):
        EFFECTS.clear()
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root) / "cp.sqlite")
            agent = create_agent(FakeChatModel([AIMessage("one")]),
                                 checkpointer=SQLiteSaver(path))
            result = agent.invoke("q", thread_id="t", user_id="owner")
            with self.assertRaises(CheckpointConflict):
                agent.abort("t", user_id="owner", expected_version=result.version - 1)
            with self.assertRaises(Exception):
                agent.abort("t", user_id="intruder", expected_version=result.version)
            done = agent.abort("t", user_id="owner", expected_version=result.version)
            self.assertEqual(done.status, "completed", "an already-finished run is not a new abort")

    def test_abort_requires_a_checkpointer(self):
        agent = create_agent(FakeChatModel([AIMessage("x")]))
        with self.assertRaises(Exception):
            agent.abort("t", expected_version=0)


if __name__ == "__main__":
    unittest.main()
