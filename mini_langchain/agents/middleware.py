"""Trusted synchronous middleware; first registered wrapper is outermost."""
from dataclasses import dataclass, replace
from typing import Any
from copy import deepcopy

@dataclass(frozen=True)
class RuntimeContext:
    thread_id: str | None
    user_id: str
    attributes: dict
    store: Any = None

    def search_memory(self, query, limit=5):
        if self.store is None:
            return []
        return self.store.search((self.user_id,),query=query,limit=limit)

@dataclass(frozen=True)
class ModelRequest:
    model: Any
    messages: tuple
    tools: tuple[str,...]
    runtime: RuntimeContext

    def override(self, **changes):
        return replace(self, **changes)

@dataclass(frozen=True)
class ToolRequest:
    call: Any
    runtime: RuntimeContext

class AgentMiddleware:
    def before_agent(self,state,runtime): pass
    def before_model(self,request): return request
    def wrap_model_call(self,request,handler): return handler(request)
    def after_model(self,response,runtime): return response
    def wrap_tool_call(self,request,handler): return handler(request)
    def after_agent(self,state,runtime): pass

def wrap_chain(middleware,method,terminal):
    """Compose nested wrappers; each continuation may be called at most once."""
    handler=terminal
    for item in reversed(middleware):
        outer=getattr(item,method)
        inner=handler
        def layer(request,outer=outer,inner=inner):
            called=False
            def once(req):
                nonlocal called
                if called:
                    raise RuntimeError("middleware continuation already used")
                called=True
                return inner(req)
            return outer(request,once)
        handler=layer
    return handler

class SkillRouter(AgentMiddleware):
    """Deterministic label-to-tool subset; labels are trusted runtime attributes."""
    def __init__(self,skills,*,attribute="skill"):
        self.skills={key:frozenset(value) for key,value in skills.items()}
        self.attribute=attribute

    def before_model(self,request):
        allowed=self.skills.get(request.runtime.attributes.get(self.attribute),frozenset())
        return request.override(tools=tuple(n for n in request.tools if n in allowed))

class ModelRouter(AgentMiddleware):
    def __init__(self,models,*,attribute="model_route"):
        self.models=dict(models)
        self.attribute=attribute

    def before_model(self,request):
        key=request.runtime.attributes.get(self.attribute)
        return request.override(model=self.models[key]) if key in self.models else request
