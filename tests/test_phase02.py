import asyncio
import threading
import unittest
from mini_langchain.core.runnable import (
    RunnableLambda, RunnableSequence, RunnableParallel, RunnablePassthrough,
    RunnableBranch, RunnableGenerator, ensure_config,
)
from mini_langchain.core.prompts import PromptTemplate, ChatPromptTemplate
from mini_langchain.core.parsers import StrOutputParser, JsonOutputParser
from mini_langchain.models.fake import FakeChatModel
from mini_langchain.core.messages import HumanMessage

class RunnableTests(unittest.TestCase):
    def test_sequence_and_reverse_pipe(self):
        chain = (lambda x: x+1) | RunnableLambda(lambda x: x*2) | (lambda x: x-3)
        self.assertIsInstance(chain, RunnableSequence)
        self.assertEqual(len(chain.steps), 3)
        self.assertEqual(chain.invoke(5), 9)

    def test_prompt_model_parser(self):
        prompt = ChatPromptTemplate.from_messages([("human", "Explain {topic}")])
        fake = FakeChatModel(["answer"])
        self.assertEqual((prompt | fake | StrOutputParser()).invoke({"topic": "LCEL"}), "answer")
        self.assertEqual(fake.calls[0], (HumanMessage("Explain LCEL"),))
        self.assertEqual(PromptTemplate("Hi {name}").invoke({"name":"Sam"}), "Hi Sam")
        with self.assertRaises(KeyError):
            PromptTemplate("{missing}").invoke({})
        self.assertEqual(JsonOutputParser().invoke('{"ok":true}'), {"ok": True})
        with self.assertRaises(ValueError):
            JsonOutputParser().invoke("not JSON")

    def test_config_binding_and_isolation(self):
        def mutate(x, config):
            config["tags"].append("local")
            config["metadata"]["new"] = 1
            return x
        def inspect_config(x, config):
            return config
        chain = (RunnableLambda(mutate) | inspect_config).with_config(
            {"tags":["base"], "metadata":{"a":1,"b":0}, "max_concurrency":2})
        supplied = {"tags":["call"], "metadata":{"b":2}}
        result = chain.invoke(0, supplied)
        self.assertEqual(result["tags"], ["base", "call"])
        self.assertEqual(result["metadata"], {"a":1,"b":2})
        self.assertEqual(supplied["tags"], ["call"])
        for bad in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                ensure_config({"max_concurrency":bad})

    def test_parallel_and_branch(self):
        chain = {"x": RunnablePassthrough(), "y": lambda x: x+2} | RunnableLambda(lambda x:x)
        self.assertEqual(chain.invoke(3), {"x":3,"y":5})
        branch = RunnableBranch((lambda x:x>0, lambda x:"first"),
                                (lambda x:x>1, lambda x:"second"), lambda x:"default")
        self.assertEqual(branch.invoke(2), "first")
        self.assertEqual(branch.invoke(-1), "default")
        with self.assertRaises(ValueError):
            RunnableParallel({})

    def test_batch_order_errors_and_limit(self):
        gate = threading.Barrier(2, timeout=3)
        lock = threading.Lock()
        active, peak = 0, 0
        def work(x):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(active, peak)
            try:
                gate.wait()
                return x*x
            finally:
                with lock:
                    active -= 1
        self.assertEqual(RunnableLambda(work).batch([4,3,2,1], {"max_concurrency":2}), [16,9,4,1])
        self.assertEqual(peak, 2)
        divide = RunnableLambda(lambda x: 10//x)
        result = divide.batch([2,0,5], return_exceptions=True)
        self.assertEqual((result[0], result[2]), (5,2))
        self.assertIsInstance(result[1], ZeroDivisionError)
        with self.assertRaises(ZeroDivisionError):
            divide.batch([0])
        self.assertEqual(divide.batch([]), [])

    def test_stream_is_lazy_and_buffering(self):
        seen = []
        def split(chunks):
            for text in chunks:
                for ch in text:
                    seen.append(ch)
                    yield ch
        gen = RunnableGenerator(split)
        chain = gen | StrOutputParser()
        stream = chain.stream("abc")
        self.assertEqual(seen, [])
        self.assertEqual(next(stream), "a")
        self.assertEqual(seen, ["a"])
        self.assertEqual(list(stream), ["b","c"])
        self.assertEqual(list((gen | RunnableLambda(str.upper)).stream("abc")), ["ABC"])
        self.assertEqual(list(gen.with_config({"tags":["x"]}).stream("ab")), ["a","b"])
        with self.assertRaises(ValueError):
            gen.invoke("")

class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_async_concurrency(self):
        active, peak = 0, 0
        gate = asyncio.Event()
        async def work(x, config):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            if active == 2:
                gate.set()
            try:
                await asyncio.wait_for(gate.wait(), 2)
                await asyncio.sleep(0)
                return x + config["metadata"]["n"]
            finally:
                active -= 1
        runnable = RunnableLambda(lambda x:x, work)
        result = await runnable.abatch([1,2,3,4], {"max_concurrency":2,"metadata":{"n":3}})
        self.assertEqual(result, [4,5,6,7])
        self.assertEqual(peak, 2)
        self.assertEqual(await RunnableParallel({"a":lambda x:x+1,"b":lambda x:x*2}).ainvoke(3), {"a":4,"b":6})

    async def test_native_async_stream_and_fallback(self):
        seen = []
        def sync(chunks):
            for s in chunks:
                yield from s
        async def native(chunks):
            async for s in chunks:
                for c in s:
                    seen.append(c)
                    yield c
        gen = RunnableGenerator(sync, native)
        stream = (gen | StrOutputParser()).astream("abc")
        self.assertEqual(await anext(stream), "a")
        self.assertEqual(seen, ["a"])
        self.assertEqual([c async for c in stream], ["b","c"])
        self.assertEqual(await gen.ainvoke("ab"), "ab")
        self.assertEqual([c async for c in RunnableGenerator(sync).astream("ab")], ["ab"])

    async def test_async_exception_and_cleanup(self):
        started = asyncio.Event()
        cleaned = asyncio.Event()
        async def work(x):
            if x == 0:
                await started.wait()
                raise ValueError("fail")
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cleaned.set()
        runnable = RunnableLambda(lambda x:x, work)
        with self.assertRaises(ValueError):
            await asyncio.wait_for(runnable.abatch([0,1], {"max_concurrency":2}), 2)
        self.assertTrue(cleaned.is_set())
        result = await RunnableLambda(lambda x:1//x).abatch([1,0], return_exceptions=True)
        self.assertIsInstance(result[1], ZeroDivisionError)
