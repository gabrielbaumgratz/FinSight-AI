"""Configuração tipada do pipeline de RAG. Gravada no trace de cada resposta."""

import hashlib
import json
from enum import StrEnum

from pydantic import BaseModel, Field


class FusionMethod(StrEnum):
    RRF = "rrf"
    WEIGHTED = "weighted"


class RAGConfig(BaseModel):
    # Recuperação
    vector_top_k: int = Field(default=40, ge=1, le=200)
    fts_top_k: int = Field(default=40, ge=0, le=200)
    use_vector: bool = True
    use_fts: bool = True
    fusion: FusionMethod = FusionMethod.RRF
    rrf_k: int = Field(default=60, ge=1, le=1000)
    vector_weight: float = Field(default=0.6, ge=0, le=1)
    candidates_to_rerank: int = Field(default=30, ge=1, le=100)
    final_sources: int = Field(default=8, ge=1, le=30)
    # Módulos avançados
    query_rewriting: bool = True
    query_expansion: bool = True
    multi_query: bool = False
    multi_query_count: int = Field(default=3, ge=1, le=5)
    metadata_filters_from_query: bool = True
    parent_expansion: bool = True
    reranker: str = "cross_encoder"
    min_rerank_score: float | None = None  # None => limiar padrão do reranker
    retrieval_cache_ttl: int = Field(default=600, ge=0, le=86400)
    # Contexto e geração
    context_token_budget: int = Field(default=6000, ge=500, le=100000)
    max_chunks_per_page: int = Field(default=2, ge=1, le=10)
    dedup_threshold: float = Field(default=0.8, ge=0.3, le=1.0)
    answer_max_tokens: int = Field(default=2000, ge=200, le=16000)
    history_turns: int = Field(default=4, ge=0, le=20)

    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()[
            :16
        ]


class RetrievalFilters(BaseModel):
    document_ids: list[str] | None = None
    company_ids: list[str] | None = None
    document_types: list[str] | None = None
    fiscal_years: list[int] | None = None
    fiscal_periods: list[str] | None = None

    def is_empty(self) -> bool:
        return not any(self.model_dump().values())
