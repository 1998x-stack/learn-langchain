"""Agent abstractions; lazy factory export avoids persistence import cycles."""
def create_agent(*args, **kwargs):
    from .harness import create_agent as factory
    return factory(*args, **kwargs)
