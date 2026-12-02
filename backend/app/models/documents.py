"""Empresas, documentos, versões, páginas, chunks, embeddings e jobs de processamento."""

import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    Computed,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UUIDPk, str_enum
from app.models.enums import (
    ChunkLevel,
    ChunkType,
    DocumentType,
    FiscalPeriod,
    JobStatus,
    ProcessingStatus,
)


class Company(UUIDPk, Timestamps, Base):
    __tablename__ = "companies"
    __table_args__ = (Index("uq_companies_org_name", "organization_id", text("lower(name)"), unique=True),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    ticker: Mapped[str | None] = mapped_column(String(20))
    country: Mapped[str | None] = mapped_column(String(2))


class Document(UUIDPk, Timestamps, Base):
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_org_created", "organization_id", "created_at"),
        Index("ix_documents_org_company_year", "organization_id", "company_id", "fiscal_year"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    company_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300))
    document_type: Mapped[DocumentType] = mapped_column(str_enum(DocumentType, "document_type"))
    fiscal_year: Mapped[int | None] = mapped_column(Integer)
    fiscal_period: Mapped[FiscalPeriod | None] = mapped_column(str_enum(FiscalPeriod, "fiscal_period"))
    period_end_date: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str | None] = mapped_column(String(3))
    status: Mapped[ProcessingStatus] = mapped_column(
        str_enum(ProcessingStatus, "processing_status"), default=ProcessingStatus.QUEUED
    )
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document_versions.id", ondelete="SET NULL", use_alter=True)
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    company: Mapped[Company | None] = relationship(lazy="joined")
    current_version: Mapped["DocumentVersion | None"] = relationship(
        foreign_keys=[current_version_id], lazy="joined", post_update=True
    )


class DocumentVersion(UUIDPk, Timestamps, Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number"),
        # Duplicidade é checada só entre documentos ativos (no serviço); excluir e reenviar funciona.
        Index("ix_document_versions_org_sha256", "organization_id", "sha256"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    original_filename: Mapped[str] = mapped_column(String(300))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(300))
    page_count: Mapped[int | None] = mapped_column(Integer)
    extracted_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)
    pipeline_version: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[ProcessingStatus] = mapped_column(
        str_enum(ProcessingStatus, "processing_status"), default=ProcessingStatus.QUEUED
    )
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DocumentPage(UUIDPk, Base):
    __tablename__ = "document_pages"
    __table_args__ = (UniqueConstraint("version_id", "page_number"),)

    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id", ondelete="CASCADE"))
    page_number: Mapped[int] = mapped_column(Integer)
    page_label: Mapped[str | None] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False)
    char_count: Mapped[int] = mapped_column(Integer)


class DocumentChunk(UUIDPk, Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("version_id", "level", "chunk_index"),
        Index("ix_document_chunks_org_doc", "organization_id", "document_id"),
        Index("ix_document_chunks_search_vector", "search_vector", postgresql_using="gin"),
    )

    # organization_id e document_id desnormalizados: o filtro de tenant fica no índice.
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id", ondelete="CASCADE"))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"), index=True
    )
    level: Mapped[ChunkLevel] = mapped_column(str_enum(ChunkLevel, "chunk_level"))
    chunk_index: Mapped[int] = mapped_column(Integer)
    chunk_type: Mapped[ChunkType] = mapped_column(str_enum(ChunkType, "chunk_type"))
    content: Mapped[str] = mapped_column(Text)
    contextualized_content: Mapped[str] = mapped_column(Text)
    section_title: Mapped[str | None] = mapped_column(String(300))
    section_path: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    token_count: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64))
    chunk_metadata: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(section_title, '')), 'A') || "
            "setweight(to_tsvector('english', contextualized_content), 'B')",
            persisted=True,
        ),
    )


class EmbeddingModel(UUIDPk, Timestamps, Base):
    __tablename__ = "embedding_models"
    __table_args__ = (UniqueConstraint("provider", "model_name", "model_version"),)

    provider: Mapped[str] = mapped_column(String(32))
    model_name: Mapped[str] = mapped_column(String(200))
    model_version: Mapped[str] = mapped_column(String(64), default="1")
    dimensions: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ChunkEmbedding(Base):
    """Vetor sem dimensão fixa na coluna; índice HNSW parcial por modelo (ADR-0002)."""

    __tablename__ = "chunk_embeddings"

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"), primary_key=True
    )
    embedding_model_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("embedding_models.id", ondelete="CASCADE"), primary_key=True
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    embedding: Mapped[list[float]] = mapped_column(Vector())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProcessingJob(UUIDPk, Timestamps, Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (Index("ix_processing_jobs_org_status", "organization_id", "status"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id", ondelete="CASCADE"))
    job_type: Mapped[str] = mapped_column(String(32), default="ingest")
    status: Mapped[JobStatus] = mapped_column(str_enum(JobStatus, "job_status"), default=JobStatus.QUEUED)
    stage: Mapped[str] = mapped_column(String(32), default="queued")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    celery_task_id: Mapped[str | None] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
