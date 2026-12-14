"""Mutable graph construction; compile captures a separate execution plan."""
from collections.abc import Mapping
from .types import START, END
from .state import state_channels
from .errors import GraphCompileError
from mini_langchain.core.runnable import coerce_to_runnable

class StateGraph:
    def __init__(self, state_schema):
        self.channels = state_channels(state_schema)
        self.nodes, self.edges, self.branches, self.joins = {}, {}, {}, []

    def add_node(self, name, action, *, destinations=()):
        if not isinstance(name, str) or not name or name in (START, END) or name in self.nodes:
            raise GraphCompileError("invalid or duplicate node name")
        if isinstance(destinations, str):
            raise GraphCompileError("destinations must be a sequence")
        destinations = tuple(destinations)
        if destinations and (any(not isinstance(d, str) or not d for d in destinations)
                             or len(set(destinations)) != len(destinations)):
            raise GraphCompileError("destinations must be distinct node names")
        self.nodes[name] = (coerce_to_runnable(action), destinations)
        return self

    def add_edge(self, start, end):
        if isinstance(start, (list, tuple)):
            sources = tuple(start)
            if len(sources) < 2 or len(set(sources)) != len(sources) or START in sources or END in sources:
                raise GraphCompileError("join requires distinct ordinary source nodes")
            if not isinstance(end, str) or not end:
                raise GraphCompileError("join target must be a node name")
            if (sources, end) not in self.joins:
                self.joins.append((sources, end))
        else:
            if not isinstance(start, str) or not start:
                raise GraphCompileError("edge source must be a node name")
            # An edge has exactly one target. Fan-out is expressed with
            # add_conditional_edges returning a list, never an implicit list here.
            if not isinstance(end, str) or not end:
                raise GraphCompileError("edge target must be a single node name")
            if end == START:
                raise GraphCompileError("START cannot be an edge target")
            targets = self.edges.setdefault(start, [])
            if end not in targets:
                targets.append(end)
        return self

    def add_conditional_edges(self, source, path, path_map=None):
        if source in self.branches:
            raise GraphCompileError("one conditional router per node")
        if path_map is not None and not isinstance(path_map, Mapping):
            raise GraphCompileError("path_map must be a mapping")
        self.branches[source] = (coerce_to_runnable(path), dict(path_map) if path_map is not None else None)
        return self

    def compile(self):
        from .pregel import CompiledStateGraph
        names = set(self.nodes)
        def target(name):
            if name not in names and name != END:
                raise GraphCompileError(f"unknown target {name!r}")
        if not self.edges.get(START):
            raise GraphCompileError("missing START edge")
        if not self.nodes:
            raise GraphCompileError("empty graph")
        for source, targets in self.edges.items():
            if source not in names and source != START:
                raise GraphCompileError(f"invalid source {source!r}")
            for dest in targets:
                target(dest)
        for sources, dest in self.joins:
            if any(s not in names for s in sources):
                raise GraphCompileError("unknown join source")
            target(dest)
        for source, (_, path_map) in self.branches.items():
            if source not in names:
                raise GraphCompileError("router source must be ordinary node")
            for dest in (path_map or {}).values():
                target(dest)
        for name, (_, destinations) in self.nodes.items():
            for dest in destinations:
                target(dest)
            if not (self.edges.get(name) or name in self.branches or destinations
                    or any(name in sources for sources, _ in self.joins)):
                raise GraphCompileError(f"node {name!r} needs outgoing edge, router, join or declared destinations")
        # Conservative reachability: routers without maps may target any node.
        reachable, todo = set(), list(self.edges[START])
        while todo:
            name = todo.pop()
            if name == END or name in reachable:
                continue
            reachable.add(name)
            todo.extend(self.edges.get(name, ()))
            todo.extend(self.nodes[name][1])
            todo.extend(dest for sources, dest in self.joins if name in sources)
            if name in self.branches:
                mapping = self.branches[name][1]
                todo.extend(names if mapping is None else mapping.values())
        if names - reachable:
            raise GraphCompileError(f"unreachable nodes: {sorted(names-reachable)}")
        return CompiledStateGraph(dict(self.channels), dict(self.nodes),
            {k:tuple(v) for k,v in self.edges.items()},
            {k:(router, dict(mapping) if mapping is not None else None)
             for k,(router,mapping) in self.branches.items()}, tuple(self.joins))
