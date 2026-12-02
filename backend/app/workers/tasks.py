"""Tasks Celery com retry exponencial para falhas transitórias."""

import uuid

import structlog
from sqlalchemy.exc import OperationalError

from app.core.errors import ProviderError
from app.database.session import sync_session
from app.ingestion.pipeline import PermanentIngestionError, mark_failed, run_ingestion
from app.workers.celery_app import celery_app

log = structlog.get_logger(__name__)
MAX_RETRIES = 3


@celery_app.task(name="run_evaluation")
def run_evaluation(embedding: str = "fastembed", llm: str = "mock") -> None:
    from app.evaluation.runner import run

    allowed_emb, allowed_llm = (
        {"fastembed", "mock", "openai", "voyage"},
        {"mock", "anthropic", "openai", "ollama", "none"},
    )
    if embedding not in allowed_emb or llm not in allowed_llm:
        log.warning("evaluation_rejected", embedding=embedding, llm=llm)
        return
    run(embedding, None, None if llm == "none" else llm)


@celery_app.task(bind=True, name="ingest_document_version", max_retries=MAX_RETRIES)
def ingest_document_version(self, job_id: str) -> None:
    jid = uuid.UUID(job_id)
    with sync_session() as session:
        try:
            run_ingestion(session, jid)
        except PermanentIngestionError as exc:
            log.warning("ingestion_failed_permanent", job_id=job_id, code=exc.code)
            mark_failed(session, jid, exc.code, str(exc), final=True)
        except (OperationalError, ProviderError, OSError) as exc:
            final = self.request.retries >= MAX_RETRIES
            log.warning("ingestion_failed_transient", job_id=job_id, final=final, error=type(exc).__name__)
            mark_failed(session, jid, "transient_error", str(exc)[:500], final=final)
            if not final:
                raise self.retry(exc=exc, countdown=10 * 2**self.request.retries) from exc
        except Exception as exc:
            log.exception("ingestion_failed_unexpected", job_id=job_id)
            mark_failed(session, jid, "internal_error", type(exc).__name__, final=True)
