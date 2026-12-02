"""Contratos de documentos, jobs, páginas e chunks."""

import uuid
from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    ChunkLevel,
    ChunkType,
    DocumentType,
    FiscalPeriod,
    JobStatus,
    ProcessingStatus,
)

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None = None
    total: int | None = None


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    ticker: str | None = None


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    version_number: int
    original_filename: str
    mime_type: str
    size_bytes: int
    page_count: int | None
    status: ProcessingStatus
    error_code: str | None
    error_message: str | None
    extracted_metadata: dict
    created_at: datetime
    processed_at: datetime | None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    document_type: DocumentType
    fiscal_year: int | None
    fiscal_period: FiscalPeriod | None
    period_end_date: date | None
    currency: str | None
    status: ProcessingStatus
    company: CompanyOut | None
    current_version: VersionOut | None
    created_at: datetime
    updated_at: datetime


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    company_name: str | None = Field(default=None, max_length=200)
    document_type: DocumentType | None = None
    fiscal_year: int | None = Field(default=None, ge=1900, le=2100)
    fiscal_period: FiscalPeriod | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    status: JobStatus
    stage: str
    progress: float
    attempts: int
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None


class UploadResponse(BaseModel):
    document: DocumentOut
    job: JobOut


class PageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    page_number: int
    page_label: str | None
    text: str
    ocr_used: bool


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    level: ChunkLevel
    chunk_index: int
    chunk_type: ChunkType
    content: str
    section_title: str | None
    section_path: list[str]
    page_start: int | None
    page_end: int | None
    token_count: int
    parent_id: uuid.UUID | None
    chunk_metadata: dict = Field(serialization_alias="metadata")
