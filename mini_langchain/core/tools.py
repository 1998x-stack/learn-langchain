"""A small, strict function-to-tool contract (scalar parameters only)."""
import inspect
import json
import math
import re
from typing import get_type_hints
from collections.abc import Mapping
from .runnable import Runnable
from .messages import ToolCall, ToolMessage

_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}

def _valid(value, annotation):
    if annotation is float:
        return type(value) in (int, float) and (type(value) is int or math.isfinite(value))
    return type(value) is annotation

class ToolValidationError(ValueError):
    pass

class BaseTool(Runnable):
    def __init__(self, func, *, name=None, description=None):
        if not inspect.isfunction(func) or inspect.iscoroutinefunction(func) or inspect.isgeneratorfunction(func) or inspect.isasyncgenfunction(func):
            raise TypeError("only synchronous regular Python functions supported")
        self.func = func
        self.name = func.__name__ if name is None else name
        self.description = inspect.getdoc(func) if description is None else description
        if not isinstance(self.name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.name):
            raise ValueError("invalid tool name")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("tool description required")
        self.signature = inspect.signature(func)
        hints = get_type_hints(func)
        self.annotations = {}
        properties, required = {}, []
        for key, p in self.signature.parameters.items():
            if p.kind not in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY) or hints.get(key) not in _TYPES:
                raise TypeError("tool parameters must be named scalar str/int/float/bool")
            annotation = hints[key]
            self.annotations[key] = annotation
            schema = {"type": _TYPES[annotation]}
            if p.default is inspect.Parameter.empty:
                required.append(key)
            else:
                if not _valid(p.default, annotation):
                    raise TypeError("default does not match annotation")
                schema["default"] = p.default
            properties[key] = schema
        self._schema = {"type": "object", "properties": properties,
                        "required": required, "additionalProperties": False}

    @property
    def args_schema(self):
        return json.loads(json.dumps(self._schema))

    def to_schema(self):
        return {"type": "function", "function": {"name": self.name,
                "description": self.description, "parameters": self.args_schema}}

    def invoke(self, input, config=None):
        if not isinstance(input, Mapping):
            raise ToolValidationError("expected object")
        try:
            bound = self.signature.bind(**dict(input))
        except TypeError:
            raise ToolValidationError("missing or unexpected arguments") from None
        bound.apply_defaults()
        for key, value in bound.arguments.items():
            if not _valid(value, self.annotations[key]):
                raise ToolValidationError("argument type mismatch: " + key)
        return self.func(**bound.arguments)

def tool(func=None, *, name=None, description=None):
    def decorate(fn):
        return BaseTool(fn, name=name, description=description)
    return decorate if func is None else decorate(func)

class ToolRegistry:
    def __init__(self, tools):
        self.tools = {}
        for item in tools:
            if not isinstance(item, BaseTool):
                raise TypeError("register BaseTool objects")
            if item.name in self.tools:
                raise ValueError("duplicate tool name")
            self.tools[item.name] = item

    def schemas(self):
        return [item.to_schema() for item in self.tools.values()]

    def execute(self, call: ToolCall, config=None, *, max_result_chars=12000):
        def error(code):
            return ToolMessage(json.dumps({"error": code}), call.id, "error")
        if call.name not in self.tools:
            return error("unknown_tool")
        try:
            args = call.args
        except (ValueError, TypeError, RecursionError):
            return error("invalid_json_arguments")
        try:
            result = self.tools[call.name].invoke(args, config)
        except ToolValidationError:
            return error("invalid_tool_arguments")
        except Exception:
            # Do not expose arbitrary exception text or local paths.
            return error("tool_execution_failed")
        try:
            content = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            return error("nonserializable_tool_result")
        if len(content) > max_result_chars:
            return error("tool_result_too_large")
        return ToolMessage(content, call.id)
