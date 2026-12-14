"""Compile a TypedDict state schema into field-level channel policies."""
from typing import Annotated, get_origin, get_args, get_type_hints, is_typeddict
from .channels import LastValue, BinaryOperatorAggregate
from .errors import GraphCompileError

def state_channels(schema):
    if not is_typeddict(schema):
        raise GraphCompileError("teaching runtime requires a TypedDict schema")
    result = {}
    for key, annotation in get_type_hints(schema, include_extras=True).items():
        # Allow Required / NotRequired wrappers around Annotated.
        while getattr(get_origin(annotation), "__name__", "") in ("Required", "NotRequired"):
            annotation = get_args(annotation)[0]
        if get_origin(annotation) is Annotated:
            _, *metadata = get_args(annotation)
            if len(metadata) != 1 or not callable(metadata[0]):
                raise GraphCompileError(f"expected one callable reducer for {key!r}")
            result[key] = BinaryOperatorAggregate(metadata[0])
        else:
            result[key] = LastValue()
    if not result:
        raise GraphCompileError("state schema must contain fields")
    return result
