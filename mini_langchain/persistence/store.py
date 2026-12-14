"""Versioned JSON key/value memory with hierarchical namespaces and lexical search."""
from dataclasses import dataclass
import json
import re
from .sqlite import file_path,reader,transaction,require_text,CheckpointConflict

@dataclass(frozen=True)
class Item:
    namespace:tuple[str,...]
    key:str
    value:dict
    version:int

def namespace_parts(namespace,*,allow_empty=False):
    if not isinstance(namespace,(tuple,list)) or (not namespace and not allow_empty):
        raise ValueError("expected namespace segments")
    return tuple(require_text(s,"namespace segment") for s in namespace)

def ns_key(namespace):
    return json.dumps(namespace,ensure_ascii=False,separators=(",",":"))

def _json_value(value):
    if not isinstance(value,dict):
        raise TypeError("memory value must be a JSON object")
    def check(v):
        if type(v) is dict:
            if any(type(k) is not str for k in v):
                raise TypeError("memory keys must be strings")
            for item in v.values(): check(item)
        elif type(v) is list:
            for item in v: check(item)
        elif v is not None and type(v) not in (str,int,float,bool):
            raise TypeError("unsupported memory value")
    check(value)
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True)

class SQLiteStore:
    def __init__(self,path):
        self.path=file_path(path)
        with reader(self.path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS memory_items(
                namespace TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
                version INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(namespace,key))""")

    @staticmethod
    def _item(row):
        if row is None or row["deleted"]:
            return None
        return Item(tuple(json.loads(row["namespace"])),row["key"],json.loads(row["value"]),row["version"])

    def get(self,namespace,key):
        ns=ns_key(namespace_parts(namespace))
        require_text(key,"key")
        with reader(self.path) as db:
            return self._item(db.execute("SELECT * FROM memory_items WHERE namespace=? AND key=?",
                                         (ns,key)).fetchone())

    def put(self,namespace,key,value,*,expected_version=None):
        namespace=namespace_parts(namespace)
        ns=ns_key(namespace)
        require_text(key,"key")
        payload=_json_value(value)
        with transaction(self.path) as db:
            old=db.execute("SELECT version,deleted FROM memory_items WHERE namespace=? AND key=?",
                           (ns,key)).fetchone()
            if expected_version is not None and (old is None or old["deleted"] or old["version"]!=expected_version):
                raise CheckpointConflict("stale memory version")
            version=1 if old is None else old["version"]+1
            db.execute("""INSERT INTO memory_items(namespace,key,value,version,deleted) VALUES(?,?,?,?,0)
                ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value,version=excluded.version,deleted=0""",
                (ns,key,payload,version))
        return Item(namespace,key,json.loads(payload),version)

    def put_once(self,namespace,key,value):
        """Atomic immutable insert-or-reuse, for explicitly approved notes.
        A different value or tombstone under the same key fails closed.
        """
        namespace=namespace_parts(namespace)
        ns=ns_key(namespace)
        require_text(key,"key")
        payload=_json_value(value)
        with transaction(self.path) as db:
            row=db.execute("SELECT * FROM memory_items WHERE namespace=? AND key=?",(ns,key)).fetchone()
            if row is not None:
                if row["deleted"] or row["value"]!=payload:
                    raise CheckpointConflict("immutable memory key conflict")
                return self._item(row)
            db.execute("INSERT INTO memory_items(namespace,key,value,version,deleted) VALUES(?,?,?,?,0)",
                       (ns,key,payload,1))
        return Item(namespace,key,json.loads(payload),1)

    def delete(self,namespace,key,*,expected_version=None):
        ns=ns_key(namespace_parts(namespace))
        require_text(key,"key")
        with transaction(self.path) as db:
            row=db.execute("SELECT version,deleted FROM memory_items WHERE namespace=? AND key=?",
                           (ns,key)).fetchone()
            if expected_version is not None and (row is None or row["deleted"] or row["version"]!=expected_version):
                raise CheckpointConflict("stale memory version")
            if row is None or row["deleted"]:
                return False
            db.execute("UPDATE memory_items SET deleted=1,value='{}',version=version+1 WHERE namespace=? AND key=?",
                       (ns,key))
            return True

    def search(self,namespace_prefix,*,query=None,limit=10):
        prefix=namespace_parts(namespace_prefix)
        if type(limit) is not int or limit<1:
            raise ValueError("positive limit required")
        if query is not None and not isinstance(query,str):
            raise TypeError("query must be text")
        tokens=lambda s:set(re.findall(r"\b\w+\b",s.casefold()))
        q=tokens(query) if query is not None else None
        hits=[]
        with reader(self.path) as db:
            for row in db.execute("SELECT * FROM memory_items WHERE deleted=0"):
                item=self._item(row)
                if item.namespace[:len(prefix)]!=prefix:
                    continue
                score=0 if q is None else len(q & tokens(json.dumps(item.value,ensure_ascii=False)))
                if q is None or score:
                    hits.append((score,item))
        hits.sort(key=lambda pair:(-pair[0],pair[1].namespace,pair[1].key))
        return [item for _,item in hits[:limit]]
