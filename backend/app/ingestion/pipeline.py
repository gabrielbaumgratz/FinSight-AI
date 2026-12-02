"""Pipeline de ingestão (executado no worker): extrai, limpa, chunka, embeda, indexa, extrai métricas.

Idempotente: cada execução apaga e regrava os dados derivados da versão numa transação.
"""

import hashlib
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.chunking.base import ChunkingConfig
from app.chunking.context import DocumentContext, contextualize, period_label
from app.chunking.hierarchy import build_hierarchy
from app.embeddings.providers import get_embedding_provider
from app.embeddings.registry import ensure_model
from app.financial.extract import extract_from_table, extract_from_text
from app.financial.normalize import to_base_units
from app.ingestion.cleaning import clean_document
from app.ingestion.extractors.docx import extract_docx
from app.ingestion.extractors.pdf import extract_pdf
from app.ingestion.extractors.txt import extract_txt
from app.ingestion.injection import find_injection_signals
from app.ingestion.metadata import infer_metadata
from app.ingestion.types import ParsedDocument
from app.ingestion.validation import DOCX_MIME, PDF_MIME
from app.integrations.storage import get_storage
from app.models import (
    ChunkEmbedding,
    Company,
    Document,
    DocumentChunk,
    DocumentPage,
    DocumentVersion,
    FinancialMetric,
    OrgAISettings,
    Organization,
    ProcessingJob,
)
from app.models.enums import (
    ChunkLevel,
    ChunkType,
    DocumentType,
    FiscalPeriod,
    JobStatus,
    ProcessingStatus,
    VerificationStatus,
)

PIPELINE_VERSION = "1.0"
log = structlog.get_logger(__name__)


class PermanentIngestionError(Exception):
    """Erro que não adianta repetir (arquivo inválido, criptografado...)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _set_stage(session: Session, job: ProcessingJob, stage: str, progress: float) -> None:
    job.stage, job.progress = stage, progress
    session.commit()


def parse_file(data: bytes, mime: str, max_pages: int) -> ParsedDocument:
    from app.ingestion.extractors.pdf import PDFExtractionError

    try:
        if mime == PDF_MIME:
            return extract_pdf(data, max_pages)
        if mime == DOCX_MIME:
            return extract_docx(data)
        return extract_txt(data)
    except PDFExtractionError as exc:
        raise PermanentIngestionError("extraction_failed", str(exc)) from exc
    except Exception as exc:
        raise PermanentIngestionError(
            "extraction_failed", f"Could not extract text: {type(exc).__name__}"
        ) from exc


def _apply_inferred_metadata(
    session: Session, document: Document, parsed: ParsedDocument, filename: str
) -> dict:
    inferred = infer_metadata(
        parsed.full_text, filename, title_hint=str(parsed.raw_metadata.get("title") or "")
    )
    if document.fiscal_year is None and inferred.fiscal_year:
        document.fiscal_year = inferred.fiscal_year
    if document.fiscal_period is None and inferred.fiscal_period:
        document.fiscal_period = inferred.fiscal_period
    if document.currency is None and inferred.currency:
        document.currency = inferred.currency
    if document.document_type == DocumentType.OTHER and inferred.document_type:
        document.document_type = inferred.document_type
    if document.company_id is None and inferred.company_name:
        company = session.scalar(
            select(Company).where(
                Company.organization_id == document.organization_id,
                func.lower(Company.name) == inferred.company_name.lower(),
            )
        )
        if company is None:
            company = Company(organization_id=document.organization_id, name=inferred.company_name)
            session.add(company)
            session.flush()
        document.company_id = company.id
    return inferred.as_dict()


def _embedding_selection(session: Session, org_id: uuid.UUID) -> tuple[str | None, str | None]:
    settings = session.get(OrgAISettings, org_id)
    if settings and settings.rag_config.get("embedding_provider"):
        return settings.rag_config["embedding_provider"], settings.rag_config.get("embedding_model")
    return None, None


def run_ingestion(session: Session, job_id: uuid.UUID) -> None:
    job = session.get(ProcessingJob, job_id, with_for_update={"skip_locked": True})
    if job is None or job.status == JobStatus.SUCCEEDED:
        return
    version = session.get(DocumentVersion, job.version_id)
    document = session.get(Document, version.document_id)
    org_id = version.organization_id
    job.status, job.attempts = JobStatus.RUNNING, job.attempts + 1
    job.started_at, job.error_code, job.error_message = datetime.now(UTC), None, None
    version.status = document.status = ProcessingStatus.PROCESSING
    session.commit()

    from app.core.config import get_settings

    data = get_storage().get(version.storage_key)
    _set_stage(session, job, "extracting", 0.1)
    parsed = parse_file(data, version.mime_type, get_settings().max_pdf_pages)
    if not parsed.blocks:
        raise PermanentIngestionError("no_text", "No extractable text found (scanned PDF without OCR?)")
    _set_stage(session, job, "cleaning", 0.25)
    clean_document(parsed)
    inferred = _apply_inferred_metadata(session, document, parsed, version.original_filename)
    company = session.get(Company, document.company_id) if document.company_id else None

    _set_stage(session, job, "chunking", 0.4)
    provider_name, model_name = _embedding_selection(session, org_id)
    provider = get_embedding_provider(provider_name, model_name)
    rag_cfg = (session.get(OrgAISettings, org_id) or OrgAISettings(rag_config={})).rag_config
    chunk_cfg = ChunkingConfig(**rag_cfg.get("chunking", {}))
    parents = build_hierarchy(parsed.blocks, chunk_cfg, embed=provider.embed_documents)
    ctx = DocumentContext(
        title=document.title,
        company=company.name if company else None,
        document_type=document.document_type.value if document.document_type else None,
        period=period_label(
            document.fiscal_year, document.fiscal_period.value if document.fiscal_period else None
        ),
    )

    # Reescrita idempotente dos dados derivados desta versão.
    for model in (FinancialMetric, DocumentChunk, DocumentPage):
        session.execute(delete(model).where(model.version_id == version.id))
    for page in parsed.pages:
        session.add(
            DocumentPage(
                version_id=version.id,
                page_number=page.number,
                page_label=page.label,
                text=page.text,
                ocr_used=page.ocr_used,
                char_count=len(page.text),
            )
        )

    children_rows: list[DocumentChunk] = []
    child_index = 0
    ocr_pages = {p.number for p in parsed.pages if p.ocr_used}
    for p_index, parent in enumerate(parents):
        parent_row = _chunk_row(
            org_id, document, version, ChunkLevel.PARENT, p_index, parent, ctx, None, ocr_pages
        )
        session.add(parent_row)
        session.flush()
        for child in parent.children:
            row = _chunk_row(
                org_id, document, version, ChunkLevel.CHILD, child_index, child, ctx, parent_row.id, ocr_pages
            )
            session.add(row)
            children_rows.append(row)
            child_index += 1
    session.flush()

    _set_stage(session, job, "embedding", 0.6)
    model_row = ensure_model(session, provider.ref)
    vectors: list[list[float]] = []
    texts = [c.contextualized_content for c in children_rows]
    for i in range(0, len(texts), 64):
        vectors.extend(provider.embed_documents(texts[i : i + 64]))
    for row, vec in zip(children_rows, vectors, strict=True):
        session.add(
            ChunkEmbedding(
                chunk_id=row.id,
                embedding_model_id=model_row.id,
                organization_id=org_id,
                document_id=document.id,
                embedding=vec,
            )
        )

    _set_stage(session, job, "extracting_metrics", 0.85)
    metric_count = _extract_metrics(session, document, version, children_rows)

    version.page_count = parsed.page_count
    version.pipeline_version = PIPELINE_VERSION
    version.extracted_metadata = {
        "inferred": inferred,
        "source_metadata": {k: str(v)[:200] for k, v in parsed.raw_metadata.items()},
        "warnings": parsed.warnings[:50],
        "chunks": len(children_rows),
        "parents": len(parents),
        "metrics": metric_count,
        "embedding_model": provider.ref.key,
        "embedding_is_mock": provider.ref.is_mock,
        "ocr_pages": sorted(ocr_pages),
    }
    version.status = document.status = ProcessingStatus.READY
    version.processed_at = datetime.now(UTC)
    version.error_code = version.error_message = None
    job.status, job.stage, job.progress = JobStatus.SUCCEEDED, "done", 1.0
    job.finished_at = datetime.now(UTC)
    session.execute(
        update(Organization)
        .where(Organization.id == org_id)
        .values(corpus_version=Organization.corpus_version + 1)
    )
    session.commit()
    log.info("ingestion_succeeded", job_id=str(job.id), chunks=len(children_rows), metrics=metric_count)


def _chunk_row(org_id, document, version, level, index, draft, ctx, parent_id, ocr_pages):
    signals = find_injection_signals(draft.content)
    return DocumentChunk(
        organization_id=org_id,
        document_id=document.id,
        version_id=version.id,
        parent_id=parent_id,
        level=level,
        chunk_index=index,
        chunk_type=draft.chunk_type,
        content=draft.content,
        contextualized_content=contextualize(draft.content, ctx, draft.section_path, draft.page_start),
        section_title=(draft.section_title or "")[:300] or None,
        section_path=[s[:200] for s in draft.section_path],
        page_start=draft.page_start,
        page_end=draft.page_end,
        token_count=draft.token_count,
        content_hash=hashlib.sha256(draft.content.encode()).hexdigest(),
        chunk_metadata={
            "injection_signals": signals,
            "ocr": bool(draft.page_start and draft.page_start in ocr_pages),
        },
    )


def _extract_metrics(
    session: Session, document: Document, version: DocumentVersion, chunks: list[DocumentChunk]
) -> int:
    period = document.fiscal_period.value if document.fiscal_period else None
    seen: set[tuple] = set()
    count = 0
    for chunk in chunks:
        context = " > ".join(chunk.section_path) + "\n" + chunk.content[:300]
        if chunk.chunk_type == ChunkType.TABLE:
            found = extract_from_table(
                chunk.content, context, document.currency, document.fiscal_year, period
            )
        else:
            found = extract_from_text(chunk.content, document.currency, document.fiscal_year, period)
        for m in found:
            key = (m.metric_type, m.fiscal_year, m.fiscal_period, m.value, m.scale)
            if key in seen:
                continue
            seen.add(key)
            session.add(
                FinancialMetric(
                    organization_id=document.organization_id,
                    document_id=document.id,
                    version_id=version.id,
                    chunk_id=chunk.id,
                    company_id=document.company_id,
                    metric_type=m.metric_type,
                    label_raw=m.label_raw,
                    value_raw=m.value_raw,
                    value=to_base_units(m.value, m.scale),
                    currency=m.currency,
                    scale=m.scale,
                    period_label=m.period_label,
                    fiscal_year=m.fiscal_year,
                    fiscal_period=FiscalPeriod(m.fiscal_period) if m.fiscal_period else None,
                    consolidation=m.consolidation,
                    page_number=chunk.page_start,
                    extraction_method=m.method,
                    confidence=m.confidence,
                    verification_status=VerificationStatus.SOURCE_VERIFIED
                    if m.verified
                    else VerificationStatus.UNVERIFIED,
                )
            )
            count += 1
    return count


def mark_failed(session: Session, job_id: uuid.UUID, code: str, message: str, final: bool) -> None:
    session.rollback()
    job = session.get(ProcessingJob, job_id)
    if job is None:
        return
    version = session.get(DocumentVersion, job.version_id)
    document = session.get(Document, version.document_id)
    job.error_code, job.error_message = code, message[:2000]
    if final:
        job.status, job.finished_at = JobStatus.FAILED, datetime.now(UTC)
        version.status = document.status = ProcessingStatus.FAILED
        version.error_code, version.error_message = code, message[:2000]
    else:
        job.status = JobStatus.QUEUED
    session.commit()
