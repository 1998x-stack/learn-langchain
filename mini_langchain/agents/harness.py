"""Graph-backed agent factory with durable, fail-closed approval boundary."""
from dataclasses import dataclass
from copy import deepcopy
from typing import TypedDict
import json
from mini_langchain.core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage, normalize_input
from mini_langchain.core.tools import ToolRegistry
from mini_langchain.core.runnable import ensure_config
from mini_langchain.graph import StateGraph,START,END
from mini_langchain.persistence.sqlite import DurableGraph,CheckpointConflict,require_text
from mini_langchain.persistence.lifecycle import RunStatus
from mini_langchain.persistence.short_memory import trim_history
from .loop import validate_history,AgentProtocolError,AgentLimitError
from .middleware import RuntimeContext,ModelRequest,ToolRequest,wrap_chain
from .structured import JsonStrategy,ToolStrategy,ProviderStrategy,StructuredOutputError

class ApprovalError(ValueError): pass

class HarnessState(TypedDict):
    messages:list
    model_calls:int
    tool_calls:int
    user_id:str
    thread_id:str | None
    attributes:dict
    visible_tools:list
    review:list
    decisions:dict
    structured_response:dict | None
    aborted:bool

@dataclass(frozen=True)
class AgentRun:
    status:str
    messages:tuple
    model_calls:int
    tool_calls:int
    structured_response:dict | None
    approval_requests:tuple
    version:int | None
    run_id:str | None

    @property
    def answer(self):
        if self.status!="completed":
            return None
        for msg in reversed(self.messages):
            if isinstance(msg,AIMessage):
                return msg.content
        return None

def _error(call,code):
    return ToolMessage(json.dumps({"error":code}),call.id,"error")

class AgentHarness:
    def __init__(self,model,tools=(),*,middleware=(),checkpointer=None,store=None,
                 approval_tools=(),response_format=None,system_prompt=None,
                 context_budget=None, max_steps=10,max_tool_calls=20,
                 graph_revision="harness-v1",final_validator=None):
        if final_validator is not None and not callable(final_validator):
            raise TypeError("final_validator must be callable")
        self.registry=ToolRegistry(tools)
        self.middleware=tuple(middleware)
        self.approval_tools=frozenset(approval_tools)
        self.strategy=response_format
        self.store=store
        self.saver=checkpointer
        self.system_prompt=system_prompt
        self.context_budget=context_budget
        self.max_steps=max_steps
        self.max_tool_calls=max_tool_calls
        if any(type(n) is not int or n<1 for n in (max_steps,max_tool_calls)):
            raise ValueError("positive execution limits required")
        if not self.approval_tools<=self.registry.tools.keys():
            raise ValueError("unknown approval tool")
        if self.approval_tools and checkpointer is None:
            raise ValueError("approval requires a persistent checkpointer")
        if response_format is not None and not isinstance(response_format,JsonStrategy):
            raise TypeError("expected JsonStrategy or ToolStrategy")
        if store is not None and checkpointer is not None and store.path==checkpointer.path:
            raise ValueError("store and checkpoint databases must be separate")
        output_name="submit_structured_response"
        if output_name in self.registry.tools:
            raise ValueError("reserved output tool name")

        def runtime(s):
            return RuntimeContext(s["thread_id"],s["user_id"],deepcopy(s["attributes"]),store)

        def notify(method,s):
            for m in self.middleware if method=="before_agent" else reversed(self.middleware):
                getattr(m,method)(deepcopy(s),runtime(s))

        def begin(s):
            notify("before_agent",s)
            return {}

        def model_node(s,config):
            history=s["messages"]
            seen=validate_history(history)
            if s["model_calls"]>=max_steps:
                raise AgentLimitError("model budget exhausted",history)
            messages=history
            if context_budget is not None:
                messages=list(trim_history(history,context_budget).messages)
            if response_format is not None:
                messages=[SystemMessage(response_format.instruction())]+messages
            req=ModelRequest(model,tuple(messages),tuple(self.registry.tools),runtime(s))
            for m in self.middleware:
                req=m.before_model(req)
            exposed=[]
            def terminal(r):
                if not isinstance(r,ModelRequest) or r.runtime!=req.runtime:
                    raise AgentProtocolError("invalid middleware model request")
                if len(set(r.tools))!=len(r.tools) or not set(r.tools)<=self.registry.tools.keys():
                    raise AgentProtocolError("middleware selected unregistered tools")
                # Wrappers can narrow the before_model selection, not expand it.
                if not set(r.tools)<=set(req.tools):
                    raise AgentProtocolError("wrapper expanded selected tools")
                validate_history(r.messages)
                exposed.extend(r.tools)
                selected=[self.registry.tools[n] for n in r.tools]
                if isinstance(response_format,ToolStrategy):
                    selected.append(response_format.output_tool)
                has_tool_history=any(isinstance(m,ToolMessage) or
                                     (isinstance(m,AIMessage) and m.tool_calls) for m in r.messages)
                if isinstance(response_format,ProviderStrategy):
                    bind=getattr(r.model,"bind_response_format",None)
                    if not callable(bind):
                        raise StructuredOutputError("model lacks explicit native schema support")
                    bound=bind(selected,response_format.output_tool.args_schema)
                elif selected or has_tool_history:
                    bound=r.model.bind_tools(selected)
                else:
                    bound=r.model
                return bound.invoke(list(r.messages),config)
            if not isinstance(req,ModelRequest):
                raise AgentProtocolError("expected ModelRequest")
            response=wrap_chain(self.middleware,"wrap_model_call",terminal)(req)
            for m in reversed(self.middleware):
                response=m.after_model(response,runtime(s))
            if not isinstance(response,AIMessage):
                raise AgentProtocolError("expected AIMessage")
            calls=response.tool_calls
            ids=[c.id for c in calls]
            if len(ids)!=len(set(ids)) or seen.intersection(ids):
                raise AgentProtocolError("duplicate tool call ID")
            if response.finish_reason not in ((None,"tool_calls","tool_use") if calls else (None,"stop","end_turn")):
                raise AgentProtocolError("incomplete model response")
            step=s["model_calls"]+1
            update={"messages":history+[response],"model_calls":step,
                    "visible_tools":exposed,"review":[],"decisions":{}}
            if calls:
                if isinstance(response_format,ToolStrategy) and any(c.name==output_name for c in calls):
                    if len(calls)!=1:
                        raise StructuredOutputError("output tool must be the only call")
                    result=response_format.validate(calls[0].arguments)
                    update["messages"] += [ToolMessage(json.dumps(result),calls[0].id)]
                    update["structured_response"]=result
                    return update
                if step>=max_steps or s["tool_calls"]+len(calls)>max_tool_calls:
                    raise AgentLimitError("agent execution budget exhausted",history+[response])
                update["review"]=[c.to_wire() for c in calls
                                  if c.name in self.approval_tools and c.name in exposed]
            elif isinstance(response_format,ToolStrategy):
                raise StructuredOutputError("missing output tool call")
            elif response_format is not None:
                update["structured_response"]=response_format.validate(response.content)
            return update

        def route(s):
            if s["structured_response"] is not None:
                return "finish"
            if not s["messages"][-1].tool_calls:
                return "finish"
            return "review" if s["review"] else "tools"

        def review_node(s,config):
            # This node has no external effects. Persist the entire decision batch.
            decisions=config.get("_approval_decisions")
            ids={c["id"] for c in s["review"]}
            if not isinstance(decisions,dict) or set(decisions)!=ids or any(
                    v not in ("approve","reject") for v in decisions.values()):
                raise ApprovalError("exact approve/reject decision for each pending call required")
            return {"decisions":dict(decisions)}

        def tools_node(s,config):
            calls=s["messages"][-1].tool_calls
            expected={c.id for c in calls if c.name in self.approval_tools and c.name in s["visible_tools"]}
            if expected!=set(s["decisions"]) or any(v not in ("approve","reject") for v in s["decisions"].values()):
                raise ApprovalError("missing or incompatible committed approval")
            # Approval is bound to the persisted raw call envelope, not just a name.
            if [c.to_wire() for c in calls if c.id in expected]!=s["review"]:
                raise ApprovalError("approval request changed")
            results=[]
            for call in calls:
                if call.name not in s["visible_tools"]:
                    results.append(_error(call,"tool_not_visible"))
                    continue
                if s["decisions"].get(call.id)=="reject":
                    results.append(_error(call,"approval_rejected"))
                    continue
                def terminal(r,original=call):
                    if not isinstance(r,ToolRequest) or r.call!=original:
                        raise ApprovalError("tool middleware cannot substitute approved calls")
                    return self.registry.execute(original,config)
                result=wrap_chain(self.middleware,"wrap_tool_call",terminal)(ToolRequest(call,runtime(s)))
                if not isinstance(result,ToolMessage) or result.tool_call_id!=call.id:
                    raise AgentProtocolError("tool wrapper must return correlated ToolMessage")
                results.append(result)
            return {"messages":s["messages"]+results,"tool_calls":s["tool_calls"]+len(calls),
                    "review":[],"decisions":{}}

        def finish(s):
            if final_validator is not None:
                final_validator(AgentRun("completed",tuple(deepcopy(s["messages"])),s["model_calls"],
                    s["tool_calls"],deepcopy(s["structured_response"]),(),None,None))
            notify("after_agent",s)
            return {}

        g=StateGraph(HarnessState)
        for name,action in [("begin",begin),("model",model_node),("review",review_node),
                            ("tools",tools_node),("finish",finish)]:
            g.add_node(name,action)
        g.add_edge(START,"begin").add_edge("begin","model")
        g.add_conditional_edges("model",route,{"finish":"finish","review":"review","tools":"tools"})
        g.add_edge("review","tools").add_edge("tools","model").add_edge("finish",END)
        self.graph=g.compile()
        self._durable=DurableGraph(self.graph,checkpointer,graph_revision=graph_revision,
                                  interrupt_nodes=("review",)) if checkpointer else None

    def _config(self,config):
        cfg=ensure_config(config)
        # Decisions cannot arrive through the ordinary invocation/config surface.
        if "_approval_decisions" in cfg:
            raise ApprovalError("use resume with versioned decisions")
        cfg.setdefault("recursion_limit",3*self.max_steps+2)
        return cfg

    def _initial(self,input,user_id,thread_id,attributes,prior=None):
        require_text(user_id,"user_id")
        messages=normalize_input(input)
        if prior is not None:
            if prior.frame.state["user_id"]!=user_id:
                raise ApprovalError("thread owner mismatch")
            if any(not isinstance(m,HumanMessage) for m in messages):
                raise ValueError("new turn accepts user messages only")
            messages=prior.frame.state["messages"]+messages
        elif self.system_prompt:
            messages=[SystemMessage(self.system_prompt)]+messages
        validate_history(messages)
        return {"messages":messages,"model_calls":0,"tool_calls":0,"user_id":user_id,
                "thread_id":thread_id,"attributes":deepcopy(attributes or {}),"visible_tools":[],
                "review":[],"decisions":{},"structured_response":None,"aborted":False}

    @staticmethod
    def _result(frame,version=None,run_id=None):
        s=frame.state
        return AgentRun("interrupted" if frame.pending else "aborted" if s.get("aborted",False) else "completed",tuple(s["messages"]),
                        s["model_calls"],s["tool_calls"],s["structured_response"],
                        tuple(deepcopy(s["review"])) if frame.pending else (),version,run_id)

    def _drive(self,cp,config,*,retry_event_id=None):
        while cp.frame.pending:
            if any(t.node=="review" for t in cp.frame.pending):
                if retry_event_id is not None:
                    raise ApprovalError("retry of review requires explicit decisions")
                return self._result(cp.frame,cp.version,cp.run_id)
            cp,_=self._durable.advance(cp.thread_id,cp.version,config,retry_event_id=retry_event_id)
            retry_event_id=None
        if retry_event_id is not None:
            raise CheckpointConflict("stale retry event ID")
        return self._result(cp.frame,cp.version,cp.run_id)

    def inspect(self,thread_id,*,user_id="local"):
        if self._durable is None:
            raise ApprovalError("inspect requires checkpointer")
        snapshot=self._durable.inspect(thread_id)
        if snapshot.checkpoint.frame.state["user_id"]!=user_id:
            raise ApprovalError("thread owner mismatch")
        return snapshot

    def invoke(self,input,config=None,*,thread_id=None,user_id="local",attributes=None):
        cfg=self._config(config)
        if self._durable is None:
            frame=self.graph.start(self._initial(input,user_id,thread_id,attributes),cfg)
            while frame.pending:
                frame,_=self.graph.advance(frame,cfg)
            return self._result(frame)
        require_text(thread_id,"thread_id")
        prior=self.saver.get(thread_id)
        if prior is not None and prior.frame.pending:
            raise CheckpointConflict("unfinished agent run; use resume")
        cp=self._durable.start(thread_id,self._initial(input,user_id,thread_id,attributes,prior),cfg,
                               expected_version=None if prior is None else prior.version)
        return self._drive(cp,cfg)

    def resume(self,thread_id,*,user_id="local",expected_version=None,run_id=None,decisions=None,config=None,
               retry_event_id=None):
        if self._durable is None:
            raise ApprovalError("resume requires checkpointer")
        cfg=self._config(config)
        snapshot=self.inspect(thread_id,user_id=user_id)
        cp=snapshot.checkpoint
        if snapshot.status==RunStatus.FAILED and retry_event_id!=snapshot.event.event_id:
            raise CheckpointConflict("failed step requires explicit retry event ID or abort")
        if snapshot.status!=RunStatus.FAILED and retry_event_id is not None:
            raise CheckpointConflict("stale retry event ID")
        if decisions is not None:
            if expected_version!=cp.version or run_id!=cp.run_id:
                raise CheckpointConflict("stale approval")
            if tuple(t.node for t in cp.frame.pending)!=("review",):
                raise ApprovalError("no pending review")
            ids={c["id"] for c in cp.frame.state["review"]}
            if not isinstance(decisions,dict) or set(decisions)!=ids or any(
                    v not in ("approve","reject") for v in decisions.values()):
                raise ApprovalError("exact approve/reject decision for each pending call required")
            cp,_=self._durable.advance(thread_id,cp.version,{**cfg,"_approval_decisions":deepcopy(decisions)},
                                       retry_event_id=retry_event_id)
            retry_event_id=None
        return self._drive(cp,cfg,retry_event_id=retry_event_id)

    def abort(self,thread_id,*,user_id="local",expected_version=None,config=None):
        """Close an unfinished run without executing any pending task.

        Durable runs retry a failed superstep on resume. For a deterministic
        failure (invalid structured output, protocol violation, exhausted
        context budget) retrying never succeeds and the thread can never accept
        a new turn. ``abort`` commits the run as finished so the thread stays
        usable, and inserts correlated error tool results for any unanswered
        tool call so the transcript stays valid. No node runs, so no new
        external effect is produced.
        """
        if self._durable is None:
            raise ApprovalError("abort requires checkpointer")
        self._config(config)
        cp=self.saver.get(thread_id)
        if cp is None:
            raise CheckpointConflict("thread not found")
        self._durable._check_revision(cp)
        if cp.frame.state["user_id"]!=user_id:
            raise ApprovalError("thread owner mismatch")
        if expected_version!=cp.version:
            raise CheckpointConflict("stale checkpoint")
        frame=cp.frame
        if not frame.pending:
            return self._result(frame,cp.version,cp.run_id)
        state=deepcopy(frame.state)
        messages=list(state["messages"])
        if messages and isinstance(messages[-1],AIMessage) and messages[-1].tool_calls:
            answered={m.tool_call_id for m in messages if isinstance(m,ToolMessage)}
            for call in messages[-1].tool_calls:
                if call.id not in answered:
                    messages.append(_error(call,"run_aborted"))
        state["messages"]=messages
        state["review"]=[]
        state["decisions"]={}
        state["structured_response"]=None
        state["aborted"]=True
        repaired=type(frame)(state,(),tuple(frozenset() for _ in frame.arrivals),frame.step)
        committed=self._durable.replace_frame(thread_id,cp.version,repaired)
        return self._result(committed.frame,committed.version,committed.run_id)

def create_agent(model,tools=(),**kwargs):
    return AgentHarness(model,tools,**kwargs)
