"""Implementações de embeddings: FastEmbed (local, real), OpenAI, Voyage e Mock (testes)."""

import hashlib
import itertools
import math
import re
from functools import lru_cache

import httpx

from app.core.config import get_settings
from app.core.errors import ProviderError, ProviderNotConfiguredError
from app.embeddings.base import EmbeddingModelRef, l2_normalize

_TOKEN = re.compile(r"[a-z0-9]+")


class MockHashEmbedding:
    """MOCK, somente para testes e demos offline. Rotulado is_mock=True em toda a cadeia.

    Hashing trick sobre palavras e bigramas: captura sobreposição lexical, não semântica.
    """

    def __init__(self, dimensions: int = 256) -> None:
        self.ref = EmbeddingModelRef("mock", "hash-embedding", "1", dimensions, is_mock=True)

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.ref.dimensions
        words = _TOKEN.findall(text.lower())
        features = words + [f"{a}_{b}" for a, b in itertools.pairwise(words)]
        for feat in features:
            h = int.from_bytes(hashlib.blake2b(feat.encode(), digest_size=8).digest(), "big")
            vec[h % self.ref.dimensions] += 1.0 if (h >> 63) & 1 else -1.0
        if not any(vec):
            vec[0] = 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


@lru_cache
def _fastembed_model(name: str, cache_dir: str):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=name, cache_dir=cache_dir)


class FastEmbedProvider:
    """Modelo ONNX local (padrão BAAI/bge-small-en-v1.5, 384d). Real, sem chave de API."""

    QUERY_PREFIX = {
        "BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: ",
        "BAAI/bge-base-en-v1.5": "Represent this sentence for searching relevant passages: ",
    }
    DIMENSIONS = {
        "BAAI/bge-small-en-v1.5": 384,
        "BAAI/bge-base-en-v1.5": 768,
        "sentence-transformers/all-MiniLM-L6-v2": 384,
        "nomic-ai/nomic-embed-text-v1.5": 768,
    }

    def __init__(self, model_name: str) -> None:
        if model_name not in self.DIMENSIONS:
            raise ProviderNotConfiguredError(f"Unsupported FastEmbed model: {model_name}")
        self.model_name = model_name
        self.ref = EmbeddingModelRef("fastembed", model_name, "1", self.DIMENSIONS[model_name])

    def _model(self):
        try:
            return _fastembed_model(self.model_name, str(get_settings().model_cache_dir))
        except Exception as exc:
            raise ProviderError(f"Could not load local embedding model: {exc}") from exc

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = [v.tolist() for v in self._model().embed(texts, batch_size=32)]
        return l2_normalize(vectors)

    def embed_query(self, text: str) -> list[float]:
        prefix = self.QUERY_PREFIX.get(self.model_name, "")
        vec = next(iter(self._model().embed([prefix + text]))).tolist()
        return l2_normalize([vec])[0]


class OpenAIEmbeddingProvider:
    DIMENSIONS = {"text-embedding-3-small": 1536, "text-embedding-3-large": 3072}

    def __init__(self, model_name: str = "text-embedding-3-small") -> None:
        key = get_settings().openai_api_key
        if key is None:
            raise ProviderNotConfiguredError("FINSIGHT_OPENAI_API_KEY is not set")
        from openai import OpenAI

        self.client = OpenAI(api_key=key.get_secret_value(), base_url=get_settings().openai_base_url)
        self.ref = EmbeddingModelRef("openai", model_name, "1", self.DIMENSIONS.get(model_name, 1536))

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        try:
            out = []
            for i in range(0, len(texts), 128):
                resp = self.client.embeddings.create(model=self.ref.model_name, input=texts[i : i + 128])
                out.extend(d.embedding for d in resp.data)
            return l2_normalize(out)
        except Exception as exc:
            raise ProviderError(f"OpenAI embeddings failed: {exc}") from exc

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class VoyageEmbeddingProvider:
    """Voyage AI (inclui modelos ajustados para finanças, ex.: voyage-finance-2)."""

    DIMENSIONS = {"voyage-finance-2": 1024, "voyage-3": 1024, "voyage-3-lite": 512}

    def __init__(self, model_name: str = "voyage-finance-2") -> None:
        key = get_settings().voyage_api_key
        if key is None:
            raise ProviderNotConfiguredError("FINSIGHT_VOYAGE_API_KEY is not set")
        self.key = key.get_secret_value()
        self.ref = EmbeddingModelRef("voyage", model_name, "1", self.DIMENSIONS.get(model_name, 1024))

    def _call(self, texts: list[str], input_type: str) -> list[list[float]]:
        try:
            resp = httpx.post(
                "https://api.voyageai.com/v1/embeddings",
                timeout=60,
                headers={"Authorization": f"Bearer {self.key}"},
                json={"model": self.ref.model_name, "input": texts, "input_type": input_type},
            )
            resp.raise_for_status()
            return l2_normalize([d["embedding"] for d in resp.json()["data"]])
        except Exception as exc:
            raise ProviderError(f"Voyage embeddings failed: {exc}") from exc

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v for i in range(0, len(texts), 64) for v in self._call(texts[i : i + 64], "document")]

    def embed_query(self, text: str) -> list[float]:
        return self._call([text], "query")[0]


def get_embedding_provider(provider: str | None = None, model: str | None = None):
    s = get_settings()
    provider = provider or s.default_embedding_provider
    if provider == "mock":
        if not s.allow_mock_providers:
            raise ProviderNotConfiguredError("Mock providers are disabled")
        return MockHashEmbedding()
    if provider == "fastembed":
        return FastEmbedProvider(model or s.default_embedding_model)
    if provider == "openai":
        return OpenAIEmbeddingProvider(model or "text-embedding-3-small")
    if provider == "voyage":
        return VoyageEmbeddingProvider(model or "voyage-finance-2")
    raise ProviderNotConfiguredError(f"Unknown embedding provider: {provider}")
