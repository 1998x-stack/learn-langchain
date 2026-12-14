"""Committed lifecycle metadata; no claim of observing uncommitted execution."""
from dataclasses import dataclass
from enum import Enum

class RunStatus(str, Enum):
    RUNNING = "running"
    INTERRUPTED = "interrupted"
    FAILED = "failed"
    COMPLETED = "completed"
    ABORTED = "aborted"

TERMINAL = frozenset((RunStatus.COMPLETED, RunStatus.ABORTED))

@dataclass(frozen=True)
class RunEvent:
    event_id: int
    thread_id: str
    run_id: str
    checkpoint_version: int
    status: RunStatus
    kind: str
    error_category: str | None

@dataclass(frozen=True)
class RunSnapshot:
    checkpoint: object
    status: RunStatus
    event: RunEvent | None

def frame_status(frame, interrupt_nodes=()):
    if not frame.pending:
        return RunStatus.ABORTED if frame.state.get("aborted") is True else RunStatus.COMPLETED
    if any(task.node in interrupt_nodes for task in frame.pending):
        return RunStatus.INTERRUPTED
    return RunStatus.RUNNING
