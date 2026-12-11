"""Load UTF-8 text files from an explicitly selected trusted corpus."""
from pathlib import Path
from .documents import Document

class TextLoader:
    def __init__(self, path, *, source=None):
        self.path = Path(path)
        self.source = source if source is not None else self.path.name

    def load(self):
        return [Document(self.path.read_text(encoding="utf-8"),
                         {"source": self.source}, id=self.source)]
