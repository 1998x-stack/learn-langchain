"""Incremental private JSONL; metadata-only event journal."""
import json
import os
from pathlib import Path
from threading import Lock

EVENT_FIELDS={
    "trial_started":set(),"trial_finished":{"status"},
    "request_admitted":{"attempt"},"request_finished":{"attempt","ok"},
    "model_reply":{"model_call","tool_requests","input_tokens","output_tokens"},
    "tool_execution":{"execution","ok"},
}
STATUSES={"passed","failed","error","skipped"}

def write_json(path,data):
    with Path(path).open("x",encoding="utf-8") as out:
        json.dump(data,out,ensure_ascii=False,indent=2,allow_nan=False)
        out.write("\n")
        out.flush();os.fsync(out.fileno())

class AppendLog:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self._file=self.path.open("x",encoding="utf-8")
        self._lock=Lock()
    def append(self,row):
        with self._lock:
            self._file.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
            self._file.flush();os.fsync(self._file.fileno())
    def __enter__(self):
        return self
    def __exit__(self,*exc):
        self._file.close()

class Journal:
    def __init__(self,log,run_id):
        self.log,self.run_id=log,run_id
        self._seq=0
        self._lock=Lock()
    def emit(self,trial_id,kind,**fields):
        if kind not in EVENT_FIELDS or set(fields)!=EVENT_FIELDS[kind]:
            raise ValueError("invalid journal event")
        if any(type(v) not in (int,bool,type(None)) for k,v in fields.items() if k!="status"):
            raise ValueError("journal accepts metadata only")
        if "status" in fields and fields["status"] not in STATUSES:
            raise ValueError("invalid trial status")
        with self._lock:
            self._seq+=1
            self.log.append({"run_id":self.run_id,"trial_id":trial_id,"sequence":self._seq,
                             "kind":kind,**fields})

def read_rows(path):
    with Path(path).open(encoding="utf-8") as src:
        return [json.loads(line) for line in src if line.strip()]
