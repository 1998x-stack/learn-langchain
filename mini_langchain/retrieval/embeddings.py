"""Pluggable embedding contract; lexical hashing is not neural inference."""
from abc import ABC, abstractmethod
import hashlib
import math
import re

class Embeddings(ABC):
    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...

class HashEmbeddings(Embeddings):
    """Stable unsigned hashed bag-of-words, L2 normalized, English-oriented."""
    def __init__(self, dimension=512):
        if type(dimension) is not int or dimension < 1:
            raise ValueError("dimension must be a positive integer")
        self.dimension = dimension

    def embed_query(self, text):
        if not isinstance(text, str):
            raise TypeError("embedding input must be text")
        vector = [0.0] * self.dimension
        for token in re.findall(r"\b\w+\b", text.casefold()):
            index = int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big") % self.dimension
            vector[index] += 1
        norm = math.hypot(*vector)
        return [v/norm for v in vector] if norm else vector

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]
