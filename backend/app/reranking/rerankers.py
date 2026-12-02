"""Rerankers: heurístico determinístico (baseline), cross-encoder local e Cohere (opcional).

Todos produzem rerank_score em [0, 1] para que o limiar de "evidência suficiente"
tenha o mesmo significado independentemente do reranker.
"""

import math
import re
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.errors import ProviderError, ProviderNotConfiguredError
from app.retrieval.query import ProcessedQuery
from app.retrieval.search import Candidate

_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_FIN_SECTIONS = (
    "results of operations",
    "management",
    "md&a",
    "financial statements",
    "income statement",
    "balance sheet",
    "cash flow",
    "risk",
    "liquidity",
    "segment",
    "outlook",
)
_NUMERIC_Q = re.compile(
    r"\b(how much|what (was|were) the|total|amount|figure|margin|percent|"
    r"revenue|income|ebitda|debt|assets|liabilities|cash)\b",
    re.I,
)


class Reranker(Protocol):
    name: str
    default_threshold: float

    def rerank(self, query: ProcessedQuery, candidates: list[Candidate]) -> list[Candidate]: ...


class HeuristicReranker:
    """Baseline sem modelo: cobertura de termos, números/anos, prior de seção e RRF."""

    name = "heuristic"
    default_threshold = 0.2

    def rerank(self, query: ProcessedQuery, candidates: list[Candidate]) -> list[Candidate]:
        terms = query.keywords
        expansions = {e for x in query.expansions for e in x.lower().split()}
        numbers = set(_NUM.findall(query.search_text))
        numeric_question = bool(_NUMERIC_Q.search(query.search_text))
        max_fused = max((c.fused_score for c in candidates), default=1.0) or 1.0
        for c in candidates:
            text = c.contextualized_content.lower()
            words = set(re.findall(r"[a-z0-9]+", text))
            coverage = sum(1 for t in terms if t in words) / max(len(terms), 1)
            exp_hits = min(sum(1 for e in expansions if e in words), 3) / 3
            num_hits = (sum(1 for n in numbers if n in text) / len(numbers)) if numbers else 0.0
            section = " > ".join(c.section_path).lower()
            section_prior = 1.0 if any(s in section for s in _FIN_SECTIONS) else 0.0
            table_bonus = 1.0 if numeric_question and c.chunk_type == "table" else 0.0
            ocr_penalty = 0.1 if c.metadata.get("ocr") else 0.0
            score = (
                0.45 * coverage
                + 0.15 * exp_hits
                + 0.15 * num_hits
                + 0.05 * section_prior
                + 0.05 * table_bonus
                + 0.15 * (c.fused_score / max_fused)
                - ocr_penalty
            )
            c.rerank_score = max(0.0, min(1.0, score))
        return sorted(candidates, key=lambda c: -(c.rerank_score or 0))


@lru_cache
def _cross_encoder(name: str, cache_dir: str):
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(model_name=name, cache_dir=cache_dir)


class CrossEncoderReranker:
    """Cross-encoder ONNX local (ms-marco-MiniLM-L-6-v2). Logits convertidos via sigmoide."""

    name = "cross_encoder"
    default_threshold = 0.05

    def __init__(self, model_name: str = "Xenova/ms-marco-MiniLM-L-6-v2") -> None:
        self.model_name = model_name

    def rerank(self, query: ProcessedQuery, candidates: list[Candidate]) -> list[Candidate]:
        if not candidates:
            return candidates
        try:
            model = _cross_encoder(self.model_name, str(get_settings().model_cache_dir))
            logits = list(model.rerank(query.standalone, [c.contextualized_content for c in candidates]))
        except Exception as exc:
            raise ProviderError(f"Local cross-encoder failed: {exc}") from exc
        for c, logit in zip(candidates, logits, strict=True):
            c.rerank_score = 1 / (1 + math.exp(-float(logit)))
        return sorted(candidates, key=lambda c: -(c.rerank_score or 0))


class CohereReranker:
    name = "cohere"
    default_threshold = 0.1

    def __init__(self, model: str = "rerank-v3.5") -> None:
        key = get_settings().cohere_api_key
        if key is None:
            raise ProviderNotConfiguredError("FINSIGHT_COHERE_API_KEY is not set")
        self.key, self.model = key.get_secret_value(), model

    def rerank(self, query: ProcessedQuery, candidates: list[Candidate]) -> list[Candidate]:
        if not candidates:
            return candidates
        try:
            resp = httpx.post(
                "https://api.cohere.com/v2/rerank",
                timeout=30,
                headers={"Authorization": f"Bearer {self.key}"},
                json={
                    "model": self.model,
                    "query": query.standalone,
                    "documents": [c.contextualized_content for c in candidates],
                },
            )
            resp.raise_for_status()
        except Exception as exc:
            raise ProviderError(f"Cohere rerank failed: {exc}") from exc
        for item in resp.json()["results"]:
            candidates[item["index"]].rerank_score = float(item["relevance_score"])
        return sorted(candidates, key=lambda c: -(c.rerank_score or 0))


def get_reranker(name: str) -> Reranker:
    if name == "heuristic":
        return HeuristicReranker()
    if name == "cross_encoder":
        return CrossEncoderReranker()
    if name == "cohere":
        return CohereReranker()
    raise ProviderNotConfiguredError(f"Unknown reranker: {name}")
