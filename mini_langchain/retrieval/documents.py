from dataclasses import dataclass, field
from copy import deepcopy

@dataclass(frozen=True)
class Document:
    page_content: str
    metadata: dict = field(default_factory=dict)
    id: str | None = None

    def __post_init__(self):
        if not isinstance(self.page_content, str):
            raise TypeError("document content must be text")
        if not isinstance(self.metadata, dict):
            raise TypeError("metadata must be a dictionary")
        if self.id is not None and (not isinstance(self.id, str) or not self.id):
            raise ValueError("document ID must be nonempty text")
        object.__setattr__(self, "metadata", deepcopy(self.metadata))
