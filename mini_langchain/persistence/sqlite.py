"""Durability at committed superstep boundaries, serialized SQLite writers."""
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import uuid
from .codec import dumps_frame, loads_frame
from mini_langchain.graph.pregel import RunFrame
from .lifecycle import RunStatus, RunEvent, RunSnapshot, frame_status, TERMINAL

class CheckpointConflict(RuntimeError):
    pass

@dataclass(frozen=True)
class Checkpoint:
    thread_id: str
    version: int
    run_id: str
    graph_revision: str
    frame: RunFrame

def require_text(value,label):
    if not isinstance(value,str) or not value.strip():
        raise ValueError(label+" must be nonempty text")
    return value

def connect(path):
    db=sqlite3.connect(str(path),timeout=10,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA synchronous=FULL")
    return db

@contextmanager
def transaction(path):
    db=connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()

@contextmanager
def reader(path):
    db=connect(path)
    try:
        yield db
    finally:
        db.close()

def file_path(path):
    if str(path)==":memory:":
        raise ValueError("use a file-backed SQLite database")
    return Path(path).resolve()

class SQLiteSaver:
    def __init__(self,path):
        self.path=file_path(path)
        with reader(self.path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS checkpoints(
                thread_id TEXT NOT NULL, version INTEGER NOT NULL,
                run_id TEXT NOT NULL, graph_revision TEXT NOT NULL,
                payload TEXT NOT NULL, PRIMARY KEY(thread_id,version))""")
            db.execute("""CREATE TABLE IF NOT EXISTS run_events(
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL, run_id TEXT NOT NULL,
                checkpoint_version INTEGER NOT NULL, status TEXT NOT NULL,
                kind TEXT NOT NULL, error_category TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS run_events_lookup ON run_events(thread_id,run_id,event_id)")

    @staticmethod
    def _decode(row):
        if row is None:
            return None
        return Checkpoint(row["thread_id"],row["version"],row["run_id"],
                          row["graph_revision"],loads_frame(row["payload"]))

    def _latest(self,db,thread_id):
        return self._decode(db.execute(
            "SELECT * FROM checkpoints WHERE thread_id=? ORDER BY version DESC LIMIT 1",
            (thread_id,)).fetchone())

    def get(self,thread_id,version=None):
        require_text(thread_id,"thread_id")
        with reader(self.path) as db:
            if version is None:
                return self._latest(db,thread_id)
            return self._decode(db.execute(
                "SELECT * FROM checkpoints WHERE thread_id=? AND version=?",
                (thread_id,version)).fetchone())

    def history(self,thread_id):
        require_text(thread_id,"thread_id")
        with reader(self.path) as db:
            return [self._decode(row) for row in db.execute(
                "SELECT * FROM checkpoints WHERE thread_id=? ORDER BY version",(thread_id,))]

    @staticmethod
    def _event(row):
        if row is None:
            return None
        return RunEvent(row["event_id"],row["thread_id"],row["run_id"],
                        row["checkpoint_version"],RunStatus(row["status"]),
                        row["kind"],row["error_category"])

    def _latest_event(self,db,cp):
        return self._event(db.execute(
            "SELECT * FROM run_events WHERE thread_id=? AND run_id=? AND checkpoint_version=? "
            "ORDER BY event_id DESC LIMIT 1",(cp.thread_id,cp.run_id,cp.version)).fetchone())

    def _record(self,db,cp,status,kind,error_category=None):
        db.execute("INSERT INTO run_events(thread_id,run_id,checkpoint_version,status,kind,error_category) "
                   "VALUES(?,?,?,?,?,?)",(cp.thread_id,cp.run_id,cp.version,status.value,kind,error_category))

    def events(self,thread_id,run_id=None):
        require_text(thread_id,"thread_id")
        with reader(self.path) as db:
            if run_id is None:
                rows=db.execute("SELECT * FROM run_events WHERE thread_id=? ORDER BY event_id",(thread_id,))
            else:
                rows=db.execute("SELECT * FROM run_events WHERE thread_id=? AND run_id=? ORDER BY event_id",
                                (thread_id,run_id))
            return [self._event(row) for row in rows]

    def _insert(self,db,checkpoint):
        db.execute("INSERT INTO checkpoints VALUES(?,?,?,?,?)",
            (checkpoint.thread_id,checkpoint.version,checkpoint.run_id,
             checkpoint.graph_revision,dumps_frame(checkpoint.frame)))

class DurableGraph:
    """Wrap the Phase 5 graph; hold the writer lock through each superstep.

    All checkpoint DB writers serialize. Node code must NOT write to this
    same database (use a separate store/effects DB). No distributed lease.
    """
    def __init__(self,graph,saver,*,graph_revision,interrupt_nodes=()):
        self.graph,self.saver=graph,saver
        self.interrupt_nodes=frozenset(interrupt_nodes)
        self.graph_revision=require_text(graph_revision,"graph_revision")

    def _check_revision(self,checkpoint):
        if checkpoint.graph_revision!=self.graph_revision:
            raise CheckpointConflict("graph revision mismatch")

    def _snapshot(self,db,cp):
        event=self.saver._latest_event(db,cp)
        return RunSnapshot(cp,event.status if event else frame_status(cp.frame,self.interrupt_nodes),event)

    def inspect(self,thread_id):
        """Read checkpoint and its latest lifecycle event from one SQLite snapshot."""
        require_text(thread_id,"thread_id")
        with reader(self.saver.path) as db:
            db.execute("BEGIN")
            cp=self.saver._latest(db,thread_id)
            if cp is None:
                raise CheckpointConflict("thread does not exist")
            self._check_revision(cp)
            return self._snapshot(db,cp)

    def start(self,thread_id,input,config=None,*,expected_version=None):
        require_text(thread_id,"thread_id")
        with transaction(self.saver.path) as db:
            current=self.saver._latest(db,thread_id)
            if current is None:
                if expected_version is not None:
                    raise CheckpointConflict("thread does not exist")
                version=0
            else:
                self._check_revision(current)
                if expected_version!=current.version or current.frame.pending:
                    raise CheckpointConflict("stale version or unfinished run")
                version=current.version+1
            frame=self.graph.start(input,config)
            cp=Checkpoint(thread_id,version,uuid.uuid4().hex,self.graph_revision,frame)
            self.saver._insert(db,cp)
            self.saver._record(db,cp,frame_status(frame,self.interrupt_nodes),"created")
            return cp

    def advance(self,thread_id,expected_version,config=None,*,retry_event_id=None):
        require_text(thread_id,"thread_id")
        failure=None
        with transaction(self.saver.path) as db:
            current=self.saver._latest(db,thread_id)
            if current is None or current.version!=expected_version:
                raise CheckpointConflict("missing or stale checkpoint")
            self._check_revision(current)
            snapshot=self._snapshot(db,current)
            if snapshot.status in TERMINAL or not current.frame.pending:
                raise CheckpointConflict("run is terminal")
            if snapshot.status==RunStatus.FAILED:
                if type(retry_event_id) is not int or retry_event_id!=snapshot.event.event_id:
                    raise CheckpointConflict("failed step requires its current retry event ID")
            elif retry_event_id is not None:
                raise CheckpointConflict("stale retry event ID")
            # The graph never mutates the committed frame. Failed node, router,
            # reducer or serialization attempts leave its version unchanged.
            try:
                frame,event=self.graph.advance(current.frame,config)
                cp=Checkpoint(thread_id,current.version+1,current.run_id,self.graph_revision,frame)
                dumps_frame(frame)
            except Exception as exc:
                # No raw message or traceback enters the durable journal.
                self.saver._record(db,current,RunStatus.FAILED,"step_failed",type(exc).__name__)
                failure=exc
            else:
                self.saver._insert(db,cp)
                self.saver._record(db,cp,frame_status(frame,self.interrupt_nodes),
                                   "retry_committed" if retry_event_id is not None else "step_committed")
        if failure is not None:
            raise failure
        return cp,event

    def resume(self,thread_id,config=None,*,retry_event_id=None):
        snapshot=self.inspect(thread_id)
        cp=snapshot.checkpoint
        while cp.frame.pending:
            if snapshot.status==RunStatus.INTERRUPTED:
                if retry_event_id is not None:
                    raise CheckpointConflict("stale retry event ID")
                return cp
            cp,_=self.advance(thread_id,cp.version,config,retry_event_id=retry_event_id)
            retry_event_id=None
            snapshot=self.inspect(thread_id)
            if snapshot.checkpoint.version!=cp.version:
                raise CheckpointConflict("concurrent advancement")
        if retry_event_id is not None:
            raise CheckpointConflict("stale retry event ID")
        return cp

    def replace_frame(self,thread_id,expected_version,frame):
        """Commit a caller-repaired frame without executing any pending task.

        Used for an explicit abort: the frame must have no pending tasks, so no
        node runs and no external effect can happen during the repair. Anything
        already committed by earlier supersteps stays committed.
        """
        require_text(thread_id,"thread_id")
        if not isinstance(frame,RunFrame) or frame.pending or any(frame.arrivals):
            raise CheckpointConflict("replacement frame must be terminal with no pending joins")
        with transaction(self.saver.path) as db:
            current=self.saver._latest(db,thread_id)
            if current is None or current.version!=expected_version:
                raise CheckpointConflict("missing or stale checkpoint")
            self._check_revision(current)
            if not current.frame.pending or frame.step!=current.frame.step:
                raise CheckpointConflict("replacement requires unfinished run at same step")
            cp=Checkpoint(thread_id,current.version+1,current.run_id,self.graph_revision,frame)
            self.saver._insert(db,cp)
            self.saver._record(db,cp,RunStatus.ABORTED,"aborted")
            return cp
