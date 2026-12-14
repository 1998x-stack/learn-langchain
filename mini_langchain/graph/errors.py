class GraphError(RuntimeError):
    """Base graph runtime error."""

class GraphCompileError(ValueError):
    pass

class InvalidUpdateError(GraphError):
    pass

class GraphRecursionError(GraphError):
    pass

class GraphTaskLimitError(GraphError):
    pass

class GraphDeadlockError(GraphError):
    pass
