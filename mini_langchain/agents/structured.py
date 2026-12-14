"""Scalar object schemas: JSON-text validation or a synthetic output tool.

ProviderStrategy requires an explicitly capable transport; local validation always runs.
"""
import inspect
from mini_langchain.core.tools import BaseTool,ToolValidationError
from mini_langchain.core.messages import ToolCall

class StructuredOutputError(ValueError): pass

class JsonStrategy:
    def __init__(self,fields):
        self.fields=dict(fields)
        if not self.fields or any(not isinstance(k,str) or not k.isidentifier() or
                                  v not in (str,int,float,bool) for k,v in self.fields.items()):
            raise ValueError("expected nonempty scalar field schema")
        def capture(**kwargs):
            """Return the final structured response, not an external action."""
            return kwargs
        capture.__signature__=inspect.Signature([
            inspect.Parameter(k,inspect.Parameter.KEYWORD_ONLY,annotation=v)
            for k,v in self.fields.items()])
        capture.__annotations__=dict(self.fields)
        self.output_tool=BaseTool(capture,name="submit_structured_response")

    def validate(self,text):
        try:
            return self.output_tool.invoke(ToolCall("output","output",text).args)
        except (ValueError,TypeError,RecursionError) as exc:
            raise StructuredOutputError("invalid structured response") from exc

    def instruction(self):
        import json
        return "Final answer must be a JSON object matching: "+json.dumps(self.output_tool.args_schema)

class ToolStrategy(JsonStrategy):
    def instruction(self):
        return "Finish by calling submit_structured_response once with the final answer fields."

class ProviderStrategy(JsonStrategy):
    """Explicit native JSON-schema request, never a silent fallback."""
    def instruction(self):
        return "Return the final answer in the configured JSON schema."
