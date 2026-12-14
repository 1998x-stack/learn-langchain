"""Bulk synchronous teaching runtime: plan -> execute -> update."""
from dataclasses import dataclass
from copy import deepcopy
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from mini_langchain.core.runnable import Runnable, ensure_config
from .types import START, END, Command, Send
from .channels import apply_writes
from .errors import InvalidUpdateError, GraphRecursionError, GraphTaskLimitError, GraphDeadlockError

@dataclass(frozen=True)
class Task:
    node: str
    arg: dict | None = None

@dataclass(frozen=True)
class RunFrame:
    """One committed barrier. In-memory only until Phase 6."""
    state: dict
    pending: tuple[Task, ...]
    arrivals: tuple[frozenset[str], ...]
    step: int = 0

@dataclass(frozen=True)
class StepEvent:
    step: int
    tasks: tuple[str, ...]
    updates: tuple[tuple[str, dict], ...]
    state: dict
    next_nodes: tuple[str, ...]

class CompiledStateGraph(Runnable):
    def __init__(self, channels, nodes, edges, branches, joins):
        self._channels, self._nodes = channels, nodes
        self._edges, self._branches, self._joins = edges, branches, joins

    def _config(self, config):
        cfg = ensure_config(config)
        for key, default in (("recursion_limit",25),("max_graph_tasks",256)):
            limit = cfg.get(key, default)
            if type(limit) is not int or limit < 1:
                raise ValueError(f"{key} must be a positive integer")
            cfg[key] = limit
        return cfg

    def _schedule(self, routes, limit):
        tasks, seen = [], set()
        for route in routes:
            if isinstance(route, Send):
                if route.node not in self._nodes or not isinstance(route.arg, dict):
                    raise InvalidUpdateError("invalid Send target or payload")
                tasks.append(Task(route.node, deepcopy(route.arg)))
            elif isinstance(route, str):
                if route == END:
                    continue
                if route not in self._nodes:
                    raise InvalidUpdateError(f"unknown route target {route!r}")
                if route not in seen:
                    tasks.append(Task(route))
                    seen.add(route)
            else:
                raise InvalidUpdateError("route must be a node name or Send")
            if len(tasks) > limit:
                raise GraphTaskLimitError("too many tasks in one superstep")
        return tuple(tasks)

    def start(self, input, config=None):
        cfg = self._config(config)
        if not isinstance(input, Mapping):
            raise InvalidUpdateError("graph input must be a mapping")
        state = apply_writes(self._channels, {}, [input])
        return RunFrame(state,self._schedule(self._edges[START],cfg["max_graph_tasks"]),
                        tuple(frozenset() for _ in self._joins))

    @staticmethod
    def _routes(value):
        if isinstance(value,(str,Send)):
            return [value]
        if isinstance(value,(tuple,list)):
            return list(value)
        raise InvalidUpdateError("router must return node name, Send, or list")

    def advance(self, frame, config=None):
        """Execute exactly one barrier, or raise without changing the frame."""
        cfg = self._config(config)
        if not frame.pending:
            raise GraphDeadlockError("frame has no pending tasks")
        if frame.step >= cfg["recursion_limit"]:
            raise GraphRecursionError("superstep limit exceeded")
        if len(frame.pending) > cfg["max_graph_tasks"]:
            raise GraphTaskLimitError("too many pending tasks")

        # EXECUTE: independent copies of the same snapshot, or private Send arg.
        def execute(task):
            action = self._nodes[task.node][0]
            node_input = deepcopy(frame.state if task.arg is None else task.arg)
            result = action.invoke(node_input, ensure_config(cfg))
            if isinstance(result, Command):
                update = {} if result.update is None else result.update
                goto = self._routes(result.goto)
                allowed = self._nodes[task.node][1]
                if any((route.node if isinstance(route,Send) else route) not in allowed for route in goto):
                    raise InvalidUpdateError("Command goto must be declared in destinations")
            else:
                update, goto = result, []
            if not isinstance(update, Mapping):
                raise InvalidUpdateError("node must return mapping or Command")
            update = deepcopy(dict(update))
            routes = list(self._edges.get(task.node,())) + goto
            if task.node in self._branches:
                router, mapping = self._branches[task.node]
                # Router sees own writes, not same-step siblings.
                local = apply_writes(self._channels,frame.state,[update])
                for route in self._routes(router.invoke(local,ensure_config(cfg))):
                    if isinstance(route,Send) or mapping is None:
                        routes.append(route)
                    else:
                        try:
                            routes.append(mapping[route])
                        except (KeyError,TypeError):
                            raise InvalidUpdateError("unknown route label") from None
            return update,routes

        workers = min(len(frame.pending),cfg.get("max_concurrency") or 4)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            completed = list(pool.map(execute,frame.pending))

        # UPDATE: validate all writes and schedule all next tasks before commit.
        updates = [update for update,_ in completed]
        state = apply_writes(self._channels,frame.state,updates)
        routes = [r for _,rs in completed for r in rs]
        finished = {task.node for task in frame.pending}
        arrivals = []
        for (sources,dest),previous in zip(self._joins,frame.arrivals):
            arrived = set(previous) | (finished & set(sources))
            if arrived == set(sources):
                routes.append(dest)
                arrived.clear()
            arrivals.append(frozenset(arrived))
        pending = self._schedule(routes,cfg["max_graph_tasks"])
        if not pending and any(arrivals):
            raise GraphDeadlockError("execution ended with an incomplete join")
        next_frame = RunFrame(state,pending,tuple(arrivals),frame.step+1)
        event = StepEvent(next_frame.step,tuple(t.node for t in frame.pending),
            tuple((t.node,deepcopy(u)) for t,u in zip(frame.pending,updates)),
            deepcopy(state),tuple(t.node for t in pending))
        return next_frame,event

    def stream_steps(self,input,config=None):
        frame = self.start(input,config)
        while frame.pending:
            frame,event = self.advance(frame,config)
            yield event

    def invoke(self,input,config=None):
        frame = self.start(input,config)
        while frame.pending:
            frame,_ = self.advance(frame,config)
        return deepcopy(frame.state)
