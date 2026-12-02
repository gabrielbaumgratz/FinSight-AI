"""Casos de uso de documentos: upload, nova versão, reprocessamento, exclusão."""

import uuid
from pathlib import PurePath

import structlog
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.ingestion.pipeline import PIPELINE_VERSION
from app.ingestion.validation import validate_upload
from app.integrations.storage import get_storage, sha256
from app.models import Company, Document, DocumentVersion, Organization, ProcessingJob
from app.models.enums import DocumentType, FiscalPeriod, JobStatus, ProcessingStatus

log = structlog.get_logger(__name__)


class QueueUnavailableError(AppError):
    status_code, code, title = 503, "queue-unavailable", "Processing queue unavailable"


async def get_document(db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    doc = await db.scalar(
        select(Document).where(
            Document.id == document_id, Document.organization_id == org_id, Document.deleted_at.is_(None)
        )
    )
    if doc is None:
        raise NotFoundError("Document not found")
    return doc


async def get_or_create_company(db: AsyncSession, org_id: uuid.UUID, name: str) -> Company:
    name = " ".join(name.split())[:200]
    company = await db.scalar(
        select(Company).where(Company.organization_id == org_id, func.lower(Company.name) == name.lower())
    )
    if company is None:
        company = Company(organization_id=org_id, name=name)
        db.add(company)
        await db.flush()
    return company


async def bump_corpus(db: AsyncSession, org_id: uuid.UUID) -> None:
    await db.execute(
        update(Organization)
        .where(Organization.id == org_id)
        .values(corpus_version=Organization.corpus_version + 1)
    )


async def create_version(
    db: AsyncSession, org_id: uuid.UUID, document: Document, filename: str, data: bytes
) -> tuple[DocumentVersion, ProcessingJob]:
    settings = get_settings()
    validated = validate_upload(filename, data, settings.max_upload_bytes)
    digest = sha256(data)
    existing = await db.scalar(
        select(DocumentVersion)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            DocumentVersion.organization_id == org_id,
            DocumentVersion.sha256 == digest,
            Document.deleted_at.is_(None),
        )
    )
    if existing is not None:
        raise ConflictError("This file was already uploaded", existing_document_id=str(existing.document_id))
    number = (
        await db.scalar(
            select(func.max(DocumentVersion.version_number)).where(DocumentVersion.document_id == document.id)
        )
        or 0
    ) + 1
    key = get_storage().put(str(org_id), digest, data, PurePath(validated.filename).suffix.lower())
    version = DocumentVersion(
        document_id=document.id,
        organization_id=org_id,
        version_number=number,
        original_filename=validated.filename,
        mime_type=validated.mime_type,
        size_bytes=validated.size,
        sha256=digest,
        storage_key=key,
    )
    db.add(version)
    await db.flush()
    document.current_version_id = version.id
    document.status = ProcessingStatus.QUEUED
    job = ProcessingJob(
        organization_id=org_id,
        version_id=version.id,
        job_type="ingest",
        idempotency_key=f"ingest:{version.id}:{PIPELINE_VERSION}:1",
    )
    db.add(job)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise ConflictError("This file was already uploaded") from exc
    return version, job


async def upload_document(
    db: AsyncSession,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    filename: str,
    data: bytes,
    *,
    title: str | None,
    company_name: str | None,
    document_type: DocumentType | None,
    fiscal_year: int | None,
    fiscal_period: FiscalPeriod | None,
    currency: str | None,
) -> tuple[Document, ProcessingJob]:
    company = await get_or_create_company(db, org_id, company_name) if company_name else None
    document = Document(
        organization_id=org_id,
        company_id=company.id if company else None,
        title=(title or PurePath(filename).stem.replace("_", " "))[:300],
        document_type=document_type or DocumentType.OTHER,
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        currency=currency,
        created_by=user_id,
    )
    db.add(document)
    await db.flush()
    _, job = await create_version(db, org_id, document, filename, data)
    return document, job


async def new_reprocess_job(db: AsyncSession, org_id: uuid.UUID, document: Document) -> ProcessingJob:
    if document.current_version_id is None:
        raise NotFoundError("Document has no version")
    attempts = (
        await db.scalar(
            select(func.count())
            .select_from(ProcessingJob)
            .where(ProcessingJob.version_id == document.current_version_id)
        )
        or 0
    )
    job = ProcessingJob(
        organization_id=org_id,
        version_id=document.current_version_id,
        job_type="ingest",
        idempotency_key=f"ingest:{document.current_version_id}:{PIPELINE_VERSION}:{attempts + 1}",
    )
    db.add(job)
    document.status = ProcessingStatus.QUEUED
    await db.flush()
    return job


async def enqueue(db: AsyncSession, job: ProcessingJob) -> None:
    """Enfileira após o commit (o worker precisa enxergar as linhas).

    Se a fila estiver indisponível, o job e o documento viram "failed" com um código claro
    (o usuário pode reprocessar) em vez de ficarem "queued" para sempre.
    """
    from app.workers.tasks import ingest_document_version

    try:
        result = ingest_document_version.delay(str(job.id))
    except Exception as exc:
        log.exception("enqueue_failed", job_id=str(job.id))
        version = await db.get(DocumentVersion, job.version_id)
        document = await db.get(Document, version.document_id) if version else None
        job.status, job.error_code = JobStatus.FAILED, "queue_unavailable"
        job.error_message = "The processing queue is unavailable. Try reprocessing later."
        for obj in (version, document):
            if obj is not None:
                obj.status = ProcessingStatus.FAILED
        if version is not None:
            version.error_code, version.error_message = job.error_code, job.error_message
        await db.commit()
        raise QueueUnavailableError() from exc
    job.celery_task_id = getattr(result, "id", None)
