"""Mensagens: roda o pipeline, persiste resposta + citações validadas + trace, emite SSE."""

import json
import uuid
from collections.abc import AsyncIterator

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.database.session import get_async_sessionmaker
from app.generation.citations import ValidationResult
from app.generation.context import BuiltContext
from app.models import Citation, Conversation, Message
from app.models.enums import MessageRole, MessageStatus
from app.rag.config import RetrievalFilters
from app.rag.pipeline import AISelection, answer_stream

log = structlog.get_logger(__name__)


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


async def get_conversation(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation:
    conv = await db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.organization_id == org_id,
            Conversation.user_id == user_id,
            Conversation.archived_at.is_(None),
        )
    )
    if conv is None:
        raise NotFoundError("Conversation not found")
    return conv


def scope_filters(scope: dict) -> RetrievalFilters:
    return RetrievalFilters(
        document_ids=[str(x) for x in scope.get("document_ids") or []] or None,
        company_ids=[str(x) for x in scope.get("company_ids") or []] or None,
        fiscal_years=scope.get("fiscal_years") or None,
    )


async def history_of(db: AsyncSession, conversation_id: uuid.UUID) -> list[tuple[str, str]]:
    rows = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.status == MessageStatus.COMPLETE)
        .order_by(Message.created_at)
    )
    return [(m.role.value, m.content) for m in rows]


def citation_rows(
    message_id: uuid.UUID, validation: ValidationResult, context: BuiltContext
) -> list[Citation]:
    sources = context.by_marker()
    flagged: dict[str, list] = {}
    for item in validation.unverified_figures:
        for marker in item["markers"]:
            flagged.setdefault(marker, []).append(item["figure"])
    rows = []
    for marker in validation.cited_markers:
        s = sources[marker]
        rows.append(
            Citation(
                message_id=message_id,
                chunk_id=s.chunk_id,
                document_id=s.document_id,
                document_title=s.document_title[:300],
                marker=marker,
                page_number=s.page_start,
                section_title=(s.section_title or "")[:300] or None,
                excerpt=s.excerpt[:4000],
                rerank_score=s.rerank_score,
                verified=marker not in flagged,
                unverified_figures=flagged.get(marker, []),
            )
        )
    return rows


async def stream_answer(
    conversation_id: uuid.UUID, org_id: uuid.UUID, user_id: uuid.UUID, question: str, selection: AISelection
) -> AsyncIterator[str]:
    """Abre sessão própria: o gerador vive além do ciclo da dependência da requisição."""
    async with get_async_sessionmaker()() as db:
        conversation = await get_conversation(db, org_id, user_id, conversation_id)
        async for chunk in _stream(db, conversation, question, selection):
            yield chunk


async def _stream(
    db: AsyncSession, conversation: Conversation, question: str, selection: AISelection
) -> AsyncIterator[str]:
    history = await history_of(db, conversation.id)
    user_msg = Message(conversation_id=conversation.id, role=MessageRole.USER, content=question)
    assistant = Message(
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT,
        status=MessageStatus.STREAMING,
        llm_provider=selection.llm.provider,
        llm_model=selection.llm.model,
        is_mock=selection.llm.is_mock,
    )
    db.add_all([user_msg, assistant])
    if conversation.title.startswith("New research"):
        conversation.title = question[:80]
    await db.commit()

    try:
        async for event in answer_stream(
            db, conversation.organization_id, question, history, scope_filters(conversation.scope), selection
        ):
            if event.type == "meta":
                assistant.retrieval_trace = event.data["trace"]
                yield sse(
                    "meta",
                    {
                        "message_id": str(assistant.id),
                        "user_message_id": str(user_msg.id),
                        "retrieval": event.data["retrieval"],
                        "provider": event.data["provider"],
                    },
                )
            elif event.type == "token":
                yield sse("token", event.data)
            elif event.type == "final":
                validation: ValidationResult = event.data["validation"]
                context: BuiltContext = event.data["context"]
                usage = event.data["usage"]
                assistant.content = validation.text
                assistant.status = MessageStatus.COMPLETE
                assistant.grounding_status = validation.status
                assistant.latency_ms = event.data["latency_ms"]
                if usage is not None:
                    assistant.prompt_tokens = usage.prompt_tokens
                    assistant.completion_tokens = usage.completion_tokens
                    if usage.served_by:
                        assistant.llm_model = usage.served_by
                assistant.retrieval_trace = {
                    **event.data["trace"],
                    "validation": {
                        "invalid_markers": validation.invalid_markers,
                        "unverified_figures": validation.unverified_figures,
                        "uncited_sentences": validation.uncited_sentences,
                    },
                }
                citations = citation_rows(assistant.id, validation, context)
                db.add_all(citations)
                await db.commit()
                yield sse(
                    "citations",
                    {
                        "content": validation.text,
                        "citations": [
                            {
                                "marker": c.marker,
                                "chunk_id": str(c.chunk_id),
                                "document_id": str(c.document_id),
                                "document_title": c.document_title,
                                "page_number": c.page_number,
                                "section_title": c.section_title,
                                "excerpt": c.excerpt,
                                "rerank_score": c.rerank_score,
                                "verified": c.verified,
                                "unverified_figures": c.unverified_figures,
                            }
                            for c in citations
                        ],
                        "invalid_markers": validation.invalid_markers,
                        "unverified_figures": validation.unverified_figures,
                    },
                )
                yield sse(
                    "done",
                    {
                        "grounding_status": validation.status.value,
                        "latency_ms": assistant.latency_ms,
                        "is_mock": assistant.is_mock,
                    },
                )
    except AppError as exc:
        await _fail(db, assistant, exc.detail)
        yield sse("error", {"title": exc.title, "detail": exc.detail})
    except Exception:
        log.exception("answer_stream_failed", message_id=str(assistant.id))
        await _fail(db, assistant, "Unexpected error while generating the answer")
        yield sse(
            "error", {"title": "Internal error", "detail": "Unexpected error while generating the answer"}
        )


async def _fail(db: AsyncSession, message: Message, detail: str) -> None:
    await db.rollback()
    msg = await db.get(Message, message.id)
    if msg is not None:
        msg.status = MessageStatus.FAILED
        msg.content = detail
        await db.commit()
