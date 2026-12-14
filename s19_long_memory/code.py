from pathlib import Path
from tempfile import TemporaryDirectory
from mini_langchain.persistence.store import SQLiteStore

def main():
    with TemporaryDirectory() as root:
        db=Path(root)/"memory.sqlite"
        store=SQLiteStore(db)
        store.put(("user-a","preferences"),"style",{"text":"concise technical explanations"})
        store.put(("user-b","preferences"),"style",{"text":"detailed explanations"})
        # Another conversation for user-a can use the same namespace.
        reopened=SQLiteStore(db)
        print(reopened.search(("user-a",),query="technical"))
        print(reopened.get(("user-a","preferences"),"style"))
        print("user-b isolated search:",reopened.search(("user-b",),query="technical"))

if __name__=="__main__":
    main()
