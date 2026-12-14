"""Example exactly-once *local SQL effect* with an atomic receipt.

Arbitrary remote actions cannot be made exactly-once by this ledger.
"""
from .sqlite import file_path, reader, transaction, require_text, CheckpointConflict

class IdempotentCounter:
    def __init__(self,path):
        self.path=file_path(path)
        with reader(self.path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS counter(id INTEGER PRIMARY KEY CHECK(id=1), value INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO counter VALUES(1,0)")
            db.execute("""CREATE TABLE IF NOT EXISTS receipts(
                operation_id TEXT PRIMARY KEY, delta INTEGER NOT NULL, result INTEGER NOT NULL)""")

    def apply(self,operation_id,delta):
        require_text(operation_id,"operation_id")
        if type(delta) is not int:
            raise TypeError("delta must be an integer")
        with transaction(self.path) as db:
            prior=db.execute("SELECT delta,result FROM receipts WHERE operation_id=?",
                             (operation_id,)).fetchone()
            if prior is not None:
                if prior["delta"]!=delta:
                    raise CheckpointConflict("operation ID reused with different input")
                return prior["result"]
            value=db.execute("SELECT value FROM counter WHERE id=1").fetchone()["value"]+delta
            db.execute("UPDATE counter SET value=? WHERE id=1",(value,))
            db.execute("INSERT INTO receipts VALUES(?,?,?)",(operation_id,delta,value))
            return value

    def value(self):
        with reader(self.path) as db:
            return db.execute("SELECT value FROM counter WHERE id=1").fetchone()["value"]

    def receipt_count(self):
        with reader(self.path) as db:
            return db.execute("SELECT COUNT(*) AS n FROM receipts").fetchone()["n"]
