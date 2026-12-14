"""Durability at committed superstep boundaries, serialized SQLite writers."""
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import uuid
from .codec import dumps_frame, loads_frame
from mini_langchain.graph.pregel import RunFrame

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

    def _insert(self,db,checkpoint):
        db.execute("INSERT INTO checkpoints VALUES(?,?,?,?,?)",
            (checkpoint.thread_id,checkpoint.version,checkpoint.run_id,
             checkpoint.graph_revision,dumps_frame(checkpoint.frame)))

class DurableGraph:
    """Wrap the Phase 5 graph; hold the writer lock through each superstep.

    All checkpoint DB writers serialize. Node code must NOT write to this
    same database (use a separate store/effects DB). No distributed lease.
    """
    def __init__(self,graph,saver,*,graph_revision):
        self.graph,self.saver=graph,saver
        self.graph_revision=require_text(graph_revision,"graph_revision")

    def _check_revision(self,checkpoint):
        if checkpoint.graph_revision!=self.graph_revision:
            raise CheckpointConflict("graph revision mismatch")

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
            return cp

    def advance(self,thread_id,expected_version,config=None):
        require_text(thread_id,"thread_id")
        with transaction(self.saver.path) as db:
            current=self.saver._latest(db,thread_id)
            if current is None or current.version!=expected_version:
                raise CheckpointConflict("missing or stale checkpoint")
            self._check_revision(current)
            if not current.frame.pending:
                raise CheckpointConflict("run already completed")
            frame,event=self.graph.advance(current.frame,config)
            cp=Checkpoint(thread_id,current.version+1,current.run_id,self.graph_revision,frame)
            self.saver._insert(db,cp)
            return cp,event

    def resume(self,thread_id,config=None):
        cp=self.saver.get(thread_id)
        if cp is None:
            raise CheckpointConflict("thread does not exist")
        self._check_revision(cp)
        while cp.frame.pending:
            cp,_=self.advance(thread_id,cp.version,config)
        return cp

    def replace_frame(self,thread_id,expected_version,frame):
        """Commit a caller-repaired frame without executing any pending task.

        Used for an explicit abort: the frame must have no pending tasks, so no
        node runs and no external effect can happen during the repair. Anything
        already committed by earlier supersteps stays committed.
        """
        require_text(thread_id,"thread_id")
        if frame.pending:
            raise CheckpointConflict("replacement frame must not contain pending tasks")
        with transaction(self.saver.path) as db:
            current=self.saver._latest(db,thread_id)
            if current is None or current.version!=expected_version:
                raise CheckpointConflict("missing or stale checkpoint")
            self._check_revision(current)
            cp=Checkpoint(thread_id,current.version+1,current.run_id,self.graph_revision,frame)
            self.saver._insert(db,cp)
            return cp
