"""Contratos de busca, conversas, mensagens, citações, métricas, comparações e settings."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    Consolidation,
    FiscalPeriod,
    GroundingStatus,
    MessageRole,
    MessageStatus,
    MetricType,
    Scale,
    VerificationStatus,
)
from app.rag.config import RAGConfig, RetrievalFilters


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    filters: RetrievalFilters = RetrievalFilters()
    config_overrides: dict = Field(default_factory=dict)


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    company: str | None
    period: str | None
    page_start: int | None
    page_end: int | None
    section_title: str | None
    chunk_type: str
    content: str
    vector_rank: int | None
    fts_rank: int | None
    fused_score: float
    rerank_score: float | None


class SearchResponse(BaseModel):
    hits: list[SearchHit]
    trace: dict
    timings_ms: dict


class Scope(BaseModel):
    document_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    company_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    fiscal_years: list[int] = Field(default_factory=list, max_length=20)


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    scope: Scope = Scope()


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    scope: Scope | None = None


class CitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    marker: str
    chunk_id: uuid.UUID | None
    document_id: uuid.UUID | None
    document_title: str
    page_number: int | None
    section_title: str | None
    excerpt: str
    rerank_score: float | None
    verified: bool
    unverified_figures: list


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    role: MessageRole
    content: str
    status: MessageStatus
    grounding_status: GroundingStatus | None
    llm_provider: str | None
    llm_model: str | None
    is_mock: bool
    latency_ms: int | None
    created_at: datetime
    citations: list[CitationOut] = []


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    scope: dict
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class MetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    document_id: uuid.UUID
    chunk_id: uuid.UUID | None
    company_id: uuid.UUID | None
    metric_type: MetricType
    label_raw: str
    value_raw: str
    value: Decimal
    currency: str | None
    scale: Scale
    period_label: str | None
    fiscal_year: int | None
    fiscal_period: FiscalPeriod | None
    consolidation: Consolidation
    page_number: int | None
    extraction_method: str
    confidence: float
    verification_status: VerificationStatus
    verification_note: str | None


class MetricUpdate(BaseModel):
    verification_status: VerificationStatus
    note: str | None = Field(default=None, max_length=500)


class ComparisonRequest(BaseModel):
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    metric_types: list[MetricType] = Field(default_factory=lambda: list(MetricType))
    include_unverified: bool = True


class ComparisonCell(BaseModel):
    document_id: uuid.UUID
    metric_id: uuid.UUID | None
    value: Decimal | None
    currency: str | None
    verification_status: VerificationStatus | None
    page_number: int | None
    confidence: float | None
    marker: str | None


class ComparisonRow(BaseModel):
    metric_type: MetricType
    cells: list[ComparisonCell]
    changes: list[dict]  # {from, to, abs_change, pct_change, comparable, reason}


class ComparisonColumn(BaseModel):
    document_id: uuid.UUID
    title: str
    company: str | None
    period: str | None
    fiscal_year: int | None


class ComparisonResponse(BaseModel):
    columns: list[ComparisonColumn]
    rows: list[ComparisonRow]
    notes: list[str]


class ProviderInfo(BaseModel):
    kind: str
    name: str
    models: list[str]
    configured: bool
    is_mock: bool = False
    # Variáveis de ambiente do servidor necessárias (as chaves nunca passam pela interface).
    env_vars: list[str] = []
    label: str | None = None
    allows_custom_model: bool = False
    # Credencial salva pela interface (a chave em si nunca vai aqui; só os últimos caracteres).
    accepts_saved_key: bool = False
    accepts_base_url: bool = False
    key_saved: bool = False
    key_hint: str | None = None
    base_url: str | None = None


class AISettingsOut(BaseModel):
    llm_provider: str
    llm_model: str
    embedding_provider: str
    embedding_model: str
    reranker: str
    rag_config: RAGConfig


class AISettingsUpdate(BaseModel):
    llm_provider: str | None = None
    llm_model: str | None = Field(default=None, max_length=100)
    embedding_provider: str | None = None
    embedding_model: str | None = Field(default=None, max_length=200)
    reranker: str | None = None
    rag_config: RAGConfig | None = None
