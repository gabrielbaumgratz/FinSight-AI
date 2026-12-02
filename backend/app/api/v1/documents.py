"""Rotas de documentos, versões, páginas, chunks e jobs."""

import base64
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select

from app.api.deps import DbSession, Org, require_role
from app.core.config import get_settings
from app.core.errors import NotFoundError, PayloadTooLargeError
from app.core.ratelimit import RateLimit
from app.integrations.storage import get_storage
from app.models import Company, Document, DocumentChunk, DocumentPage, ProcessingJob
from app.models.enums import (
    ChunkLevel,
    DocumentType,
    FiscalPeriod,
    ProcessingStatus,
    Role,
)
from app.schemas.documents import (
    ChunkOut,
    CompanyOut,
    DocumentOut,
    DocumentUpdate,
    JobOut,
    Page,
    PageOut,
    UploadResponse,
)
from app.services import documents as svc
from app.services.audit import audit

router = APIRouter(tags=["documents"])


async def _read_limited(file: UploadFile) -> bytes:
    limit = get_settings().max_upload_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLargeError(f"File exceeds the {limit // (1024 * 1024)} MB limit")
    return data


@router.post(
    "/documents",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit("upload"))],
)
async def upload(
    request: Request,
    db: DbSession,
    ctx: Annotated[Org, require_role(Role.ANALYST)],
    file: UploadFile = File(...),
    title: str | None = Form(default=None, max_length=300),
    company_name: str | None = Form(default=None, max_length=200),
    document_type: DocumentType | None = Form(default=None),
    fiscal_year: int | None = Form(default=None, ge=1900, le=2100),
    fiscal_period: FiscalPeriod | None = Form(default=None),
    currency: str | None = Form(default=None, pattern=r"^[A-Z]{3}$"),
):
    data = await _read_limited(file)
    document, job = await svc.upload_document(
        db,
        ctx.organization_id,
        ctx.user.id,
        file.filename or "document",
        data,
        title=title,
        company_name=company_name,
        document_type=document_type,
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        currency=currency,
    )
    audit(
        db,
        "document.upload",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="document",
        resource_id=document.id,
        size=len(data),
    )
    await db.commit()
    await svc.enqueue(db, job)
    await db.commit()
    await db.refresh(document)
    await db.refresh(job)
    return UploadResponse(document=DocumentOut.model_validate(document), job=JobOut.model_validate(job))


def _encode_cursor(doc: Document) -> str:
    return base64.urlsafe_b64encode(f"{doc.created_at.isoformat()}|{doc.id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    raw = base64.urlsafe_b64decode(cursor.encode()).decode()
    ts, did = raw.split("|")
    return datetime.fromisoformat(ts), uuid.UUID(did)


@router.get("/documents", response_model=Page[DocumentOut])
async def list_documents(
    ctx: Org,
    db: DbSession,
    q: str | None = Query(default=None, max_length=200),
    company_id: uuid.UUID | None = None,
    document_type: DocumentType | None = None,
    fiscal_year: int | None = None,
    fiscal_period: FiscalPeriod | None = None,
    status_: ProcessingStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
):
    stmt = select(Document).where(
        Document.organization_id == ctx.organization_id, Document.deleted_at.is_(None)
    )
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
        like = f"%{escaped}%"
        stmt = stmt.outerjoin(Company, Company.id == Document.company_id).where(
            or_(Document.title.ilike(like), Company.name.ilike(like))
        )
    for column, value in (
        (Document.company_id, company_id),
        (Document.document_type, document_type),
        (Document.fiscal_year, fiscal_year),
        (Document.fiscal_period, fiscal_period),
        (Document.status, status_),
    ):
        if value is not None:
            stmt = stmt.where(column == value)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    if cursor:
        ts, did = _decode_cursor(cursor)
        stmt = stmt.where(or_(Document.created_at < ts, (Document.created_at == ts) & (Document.id < did)))
    rows = list(
        (
            await db.scalars(stmt.order_by(Document.created_at.desc(), Document.id.desc()).limit(limit + 1))
        ).unique()
    )
    next_cursor = _encode_cursor(rows[limit - 1]) if len(rows) > limit else None
    return Page[DocumentOut](
        items=[DocumentOut.model_validate(d) for d in rows[:limit]], next_cursor=next_cursor, total=total
    )


@router.get("/companies", response_model=list[CompanyOut])
async def list_companies(ctx: Org, db: DbSession):
    rows = await db.scalars(
        select(Company).where(Company.organization_id == ctx.organization_id).order_by(Company.name)
    )
    return list(rows)


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(document_id: uuid.UUID, ctx: Org, db: DbSession):
    return await svc.get_document(db, ctx.organization_id, document_id)


@router.patch("/documents/{document_id}", response_model=DocumentOut)
async def update_document(
    document_id: uuid.UUID,
    body: DocumentUpdate,
    request: Request,
    db: DbSession,
    ctx: Annotated[Org, require_role(Role.ANALYST)],
):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    data = body.model_dump(exclude_unset=True)
    if "company_name" in data:
        name = data.pop("company_name")
        doc.company_id = (await svc.get_or_create_company(db, ctx.organization_id, name)).id if name else None
    for key, value in data.items():
        setattr(doc, key, value)
    await svc.bump_corpus(db, ctx.organization_id)
    audit(
        db,
        "document.update",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="document",
        resource_id=doc.id,
        fields=sorted(body.model_dump(exclude_unset=True)),
    )
    await db.commit()
    await db.refresh(doc)
    return doc


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID, request: Request, db: DbSession, ctx: Annotated[Org, require_role(Role.ADMIN)]
):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    doc.deleted_at = datetime.now(UTC)  # some da busca imediatamente (filtro deleted_at)
    await svc.bump_corpus(db, ctx.organization_id)
    audit(
        db,
        "document.delete",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="document",
        resource_id=doc.id,
    )
    await db.commit()


@router.get("/documents/{document_id}/file")
async def download_file(document_id: uuid.UUID, request: Request, ctx: Org, db: DbSession):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    version = doc.current_version
    if version is None:
        raise NotFoundError("No file for this document")
    audit(
        db,
        "document.download",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="document",
        resource_id=doc.id,
    )
    await db.commit()
    return FileResponse(
        get_storage().path(version.storage_key),
        media_type=version.mime_type,
        filename=version.original_filename,
        content_disposition_type="inline",
    )


@router.get("/documents/{document_id}/pages", response_model=list[PageOut])
async def get_pages(
    document_id: uuid.UUID,
    ctx: Org,
    db: DbSession,
    from_: int = Query(default=1, alias="from", ge=1),
    to: int = Query(default=50, ge=1),
):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    if doc.current_version_id is None:
        return []
    rows = await db.scalars(
        select(DocumentPage)
        .where(
            DocumentPage.version_id == doc.current_version_id,
            DocumentPage.page_number.between(from_, min(to, from_ + 99)),
        )
        .order_by(DocumentPage.page_number)
    )
    return list(rows)


@router.get("/documents/{document_id}/chunks", response_model=Page[ChunkOut])
async def get_chunks(
    document_id: uuid.UUID,
    ctx: Org,
    db: DbSession,
    level: ChunkLevel = ChunkLevel.CHILD,
    page: int | None = Query(default=None, ge=1),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, le=200),
):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    stmt = select(DocumentChunk).where(
        DocumentChunk.organization_id == ctx.organization_id,
        DocumentChunk.version_id == doc.current_version_id,
        DocumentChunk.level == level,
    )
    if page is not None:
        stmt = stmt.where(DocumentChunk.page_start <= page, DocumentChunk.page_end >= page)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = list(await db.scalars(stmt.order_by(DocumentChunk.chunk_index).offset(offset).limit(limit)))
    nxt = str(offset + limit) if offset + limit < (total or 0) else None
    return Page[ChunkOut](items=[ChunkOut.model_validate(r) for r in rows], next_cursor=nxt, total=total)


@router.post(
    "/documents/{document_id}/reprocess", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED
)
async def reprocess(
    document_id: uuid.UUID, request: Request, db: DbSession, ctx: Annotated[Org, require_role(Role.ANALYST)]
):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    job = await svc.new_reprocess_job(db, ctx.organization_id, doc)
    audit(
        db,
        "document.reprocess",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="document",
        resource_id=doc.id,
    )
    await db.commit()
    await svc.enqueue(db, job)
    await db.commit()
    await db.refresh(job)
    return job


@router.post(
    "/documents/{document_id}/versions",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(RateLimit("upload"))],
)
async def new_version(
    document_id: uuid.UUID,
    request: Request,
    db: DbSession,
    ctx: Annotated[Org, require_role(Role.ANALYST)],
    file: UploadFile = File(...),
):
    doc = await svc.get_document(db, ctx.organization_id, document_id)
    data = await _read_limited(file)
    _, job = await svc.create_version(db, ctx.organization_id, doc, file.filename or "document", data)
    audit(
        db,
        "document.new_version",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="document",
        resource_id=doc.id,
    )
    await db.commit()
    await svc.enqueue(db, job)
    await db.commit()
    await db.refresh(doc)
    await db.refresh(job)
    return UploadResponse(document=DocumentOut.model_validate(doc), job=JobOut.model_validate(job))


@router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: uuid.UUID, ctx: Org, db: DbSession):
    job = await db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.id == job_id, ProcessingJob.organization_id == ctx.organization_id
        )
    )
    if job is None:
        raise NotFoundError("Job not found")
    return job


@router.get("/jobs", response_model=list[JobOut])
async def list_jobs(ctx: Org, db: DbSession, document_id: uuid.UUID | None = None):
    stmt = select(ProcessingJob).where(ProcessingJob.organization_id == ctx.organization_id)
    if document_id:
        doc = await svc.get_document(db, ctx.organization_id, document_id)
        stmt = stmt.where(ProcessingJob.version_id == doc.current_version_id)
    return list(await db.scalars(stmt.order_by(ProcessingJob.created_at.desc()).limit(50)))
