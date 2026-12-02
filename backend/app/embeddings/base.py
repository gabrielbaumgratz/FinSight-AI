"""Abstração de provedor de embeddings (ADR-0006)."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True, slots=True)
class EmbeddingModelRef:
    provider: str
    model_name: str
    model_version: str
    dimensions: int
    is_mock: bool = False

    @property
    def key(self) -> str:
        return f"{self.provider}/{self.model_name}@{self.model_version}"


class EmbeddingProvider(Protocol):
    ref: EmbeddingModelRef

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def l2_normalize(vectors: list[list[float]]) -> list[list[float]]:
    arr = np.asarray(vectors, dtype=np.float32)
    arr /= np.linalg.norm(arr, axis=1, keepdims=True) + 1e-12
    return arr.tolist()
