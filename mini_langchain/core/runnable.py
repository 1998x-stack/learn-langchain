"""Small LCEL engine. Explicit config; local (not global) concurrency limits."""
from __future__ import annotations
import asyncio
import inspect
from abc import ABC, abstractmethod
from collections.abc import Mapping, Callable, Iterator, AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypedDict, Generic, TypeVar

I = TypeVar("I")
O = TypeVar("O")

class RunnableConfig(TypedDict, total=False):
    tags: list[str]
    metadata: dict[str, Any]
    configurable: dict[str, Any]
    max_concurrency: int | None
    recursion_limit: int
    max_graph_tasks: int

def ensure_config(config=None) -> RunnableConfig:
    result = dict(config or {})
    limit = result.get("max_concurrency")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("max_concurrency must be a positive integer")
    for key in ("metadata", "configurable"):
        if key in result:
            result[key] = dict(result[key])
    if "tags" in result:
        result["tags"] = list(result["tags"])
    return result

def merge_configs(base, override):
    a, b = ensure_config(base), ensure_config(override)
    result = {**a, **b}
    for key in ("metadata", "configurable"):
        if key in a or key in b:
            result[key] = {**a.get(key, {}), **b.get(key, {})}
    if "tags" in a or "tags" in b:
        result["tags"] = list(dict.fromkeys(a.get("tags", []) + b.get("tags", [])))
    return ensure_config(result)

def _workers(config, count):
    return min(count, config.get("max_concurrency") or 4)

def _collect(chunks):
    """Additive chunks only; a single arbitrary object is also valid."""
    iterator = iter(chunks)
    try:
        result = next(iterator)
    except StopIteration:
        raise ValueError("empty stream cannot become a value") from None
    for chunk in iterator:
        try:
            result = result + chunk
        except TypeError:
            raise TypeError("multiple stream chunks must be additive") from None
    return result

async def _acollect(chunks):
    found = False
    async for chunk in chunks:
        if not found:
            result, found = chunk, True
        else:
            try:
                result = result + chunk
            except TypeError:
                raise TypeError("multiple stream chunks must be additive") from None
    if not found:
        raise ValueError("empty stream cannot become a value")
    return result

async def _gather(calls, limit, return_exceptions=False):
    semaphore = asyncio.Semaphore(limit)
    async def run(call):
        async with semaphore:
            try:
                return await call()
            except Exception as exc:
                if return_exceptions:
                    return exc
                raise
    tasks = [asyncio.create_task(run(call)) for call in calls]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

class Runnable(ABC, Generic[I, O]):
    @abstractmethod
    def invoke(self, input: I, config: RunnableConfig | None = None) -> O: ...

    async def ainvoke(self, input, config=None):
        # Cancellation stops the await, not an already executing worker thread.
        return await asyncio.to_thread(self.invoke, input, ensure_config(config))

    def batch(self, inputs, config=None, *, return_exceptions=False):
        inputs = list(inputs)
        cfg = ensure_config(config)
        if not inputs:
            return []
        def run(value):
            try:
                return self.invoke(value, ensure_config(cfg))
            except Exception as exc:
                if return_exceptions:
                    return exc
                raise
        with ThreadPoolExecutor(max_workers=_workers(cfg, len(inputs))) as pool:
            return list(pool.map(run, inputs))

    async def abatch(self, inputs, config=None, *, return_exceptions=False):
        inputs = list(inputs)
        cfg = ensure_config(config)
        if not inputs:
            return []
        calls = [lambda value=value: self.ainvoke(value, ensure_config(cfg)) for value in inputs]
        return await _gather(calls, _workers(cfg, len(inputs)), return_exceptions)

    def stream(self, input, config=None):
        yield self.invoke(input, ensure_config(config))

    async def astream(self, input, config=None):
        yield await self.ainvoke(input, ensure_config(config))

    def transform(self, chunks, config=None):
        # A regular runnable is a buffering boundary.
        yield from self.stream(_collect(chunks), ensure_config(config))

    async def atransform(self, chunks, config=None):
        async for chunk in self.astream(await _acollect(chunks), ensure_config(config)):
            yield chunk

    def __or__(self, other):
        return RunnableSequence(self, coerce_to_runnable(other))

    def __ror__(self, other):
        return RunnableSequence(coerce_to_runnable(other), self)

    def with_config(self, config):
        return RunnableBinding(self, ensure_config(config))

def _accepts_config(fn):
    try:
        p = inspect.signature(fn).parameters.get("config")
        return p is not None and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
    except (TypeError, ValueError):
        return False

def _call(fn, value, config):
    return fn(value, config=ensure_config(config)) if _accepts_config(fn) else fn(value)

class RunnableLambda(Runnable):
    def __init__(self, func: Callable, afunc: Callable | None = None):
        if not callable(func) or (afunc is not None and not callable(afunc)):
            raise TypeError("expected callable")
        if inspect.iscoroutinefunction(func):
            raise TypeError("use a synchronous func and optional async afunc")
        self.func, self.afunc = func, afunc

    def invoke(self, input, config=None):
        return _call(self.func, input, ensure_config(config))

    async def ainvoke(self, input, config=None):
        if self.afunc is not None:
            return await _call(self.afunc, input, ensure_config(config))
        return await super().ainvoke(input, config)

class RunnableSequence(Runnable):
    def __init__(self, *steps):
        self.steps = tuple(s for step in steps for s in (
            step.steps if isinstance(step, RunnableSequence) else (coerce_to_runnable(step),)))
        if len(self.steps) < 2:
            raise ValueError("sequence needs at least two steps")

    def invoke(self, input, config=None):
        cfg = ensure_config(config)
        for step in self.steps:
            input = step.invoke(input, ensure_config(cfg))
        return input

    async def ainvoke(self, input, config=None):
        cfg = ensure_config(config)
        for step in self.steps:
            input = await step.ainvoke(input, ensure_config(cfg))
        return input

    def transform(self, chunks, config=None):
        cfg = ensure_config(config)
        for step in self.steps:
            chunks = step.transform(chunks, ensure_config(cfg))
        yield from chunks

    def stream(self, input, config=None):
        yield from self.transform(iter([input]), config)

    async def atransform(self, chunks, config=None):
        cfg = ensure_config(config)
        for step in self.steps:
            chunks = step.atransform(chunks, ensure_config(cfg))
        async for chunk in chunks:
            yield chunk

    async def astream(self, input, config=None):
        async def source():
            yield input
        async for chunk in self.atransform(source(), config):
            yield chunk

class RunnableParallel(Runnable):
    """Fan out one input; collect branch results in insertion order."""
    def __init__(self, steps: Mapping):
        if not steps or any(not isinstance(k, str) for k in steps):
            raise ValueError("parallel requires nonempty string-keyed mapping")
        self.steps = {key: coerce_to_runnable(value) for key, value in steps.items()}

    def invoke(self, input, config=None):
        cfg = ensure_config(config)
        def run(step):
            return step.invoke(input, ensure_config(cfg))
        with ThreadPoolExecutor(max_workers=_workers(cfg, len(self.steps))) as pool:
            return dict(zip(self.steps, pool.map(run, self.steps.values())))

    async def ainvoke(self, input, config=None):
        cfg = ensure_config(config)
        calls = [lambda step=step: step.ainvoke(input, ensure_config(cfg)) for step in self.steps.values()]
        return dict(zip(self.steps, await _gather(calls, _workers(cfg, len(calls)))))

class RunnablePassthrough(Runnable):
    def invoke(self, input, config=None):
        return input

    def transform(self, chunks, config=None):
        yield from chunks

    async def atransform(self, chunks, config=None):
        async for chunk in chunks:
            yield chunk

class RunnableBranch(Runnable):
    def __init__(self, *branches):
        if len(branches) < 2:
            raise ValueError("need at least one condition/action pair and default")
        self.branches = tuple((coerce_to_runnable(condition), coerce_to_runnable(action))
                              for condition, action in branches[:-1])
        self.default = coerce_to_runnable(branches[-1])

    def invoke(self, input, config=None):
        cfg = ensure_config(config)
        for condition, action in self.branches:
            if condition.invoke(input, ensure_config(cfg)):
                return action.invoke(input, ensure_config(cfg))
        return self.default.invoke(input, ensure_config(cfg))

    async def ainvoke(self, input, config=None):
        cfg = ensure_config(config)
        for condition, action in self.branches:
            if await condition.ainvoke(input, ensure_config(cfg)):
                return await action.ainvoke(input, ensure_config(cfg))
        return await self.default.ainvoke(input, ensure_config(cfg))

class RunnableBinding(Runnable):
    def __init__(self, bound, config):
        self.bound, self.config = bound, ensure_config(config)

    def invoke(self, input, config=None):
        return self.bound.invoke(input, merge_configs(self.config, config))

    async def ainvoke(self, input, config=None):
        return await self.bound.ainvoke(input, merge_configs(self.config, config))

    def batch(self, inputs, config=None, *, return_exceptions=False):
        return self.bound.batch(inputs, merge_configs(self.config, config), return_exceptions=return_exceptions)

    async def abatch(self, inputs, config=None, *, return_exceptions=False):
        return await self.bound.abatch(inputs, merge_configs(self.config, config), return_exceptions=return_exceptions)

    def stream(self, input, config=None):
        yield from self.bound.stream(input, merge_configs(self.config, config))

    async def astream(self, input, config=None):
        async for chunk in self.bound.astream(input, merge_configs(self.config, config)):
            yield chunk

    def transform(self, chunks, config=None):
        yield from self.bound.transform(chunks, merge_configs(self.config, config))

    async def atransform(self, chunks, config=None):
        async for chunk in self.bound.atransform(chunks, merge_configs(self.config, config)):
            yield chunk

class RunnableGenerator(Runnable):
    """Iterator-to-iterator transform. Optional native async transform."""
    def __init__(self, transform, atransform=None):
        self.fn, self.afn = transform, atransform

    def transform(self, chunks, config=None):
        yield from _call(self.fn, chunks, ensure_config(config))

    def stream(self, input, config=None):
        yield from self.transform(iter([input]), config)

    def invoke(self, input, config=None):
        return _collect(self.stream(input, config))

    async def atransform(self, chunks, config=None):
        if self.afn is None:
            # Explicit fallback: buffer upstream, then run the synchronous
            # transform in a worker and emit its collected result.
            yield await asyncio.to_thread(self.invoke, await _acollect(chunks), ensure_config(config))
        else:
            async for chunk in _call(self.afn, chunks, ensure_config(config)):
                yield chunk

    async def astream(self, input, config=None):
        async def source():
            yield input
        async for chunk in self.atransform(source(), config):
            yield chunk

    async def ainvoke(self, input, config=None):
        return await _acollect(self.astream(input, config))

def coerce_to_runnable(value):
    if isinstance(value, Runnable):
        return value
    if isinstance(value, Mapping):
        return RunnableParallel(value)
    if callable(value):
        return RunnableLambda(value)
    raise TypeError("expected Runnable, callable or mapping")
