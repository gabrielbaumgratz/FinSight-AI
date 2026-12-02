"""Rotas de busca (sem LLM), conversas e mensagens com streaming SSE."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import DbSession, Org
from app.chunking.context import period_label
from app.core.errors import NotFoundError
from app.core.ratelimit import RateLimit
from app.models import Conversation, Document, FinancialMetric, Message
from app.models.enums import MetricType
from app.rag.pipeline import retrieve
from app.schemas.research import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    MessageCreate,
    SearchHit,
    SearchRequest,
    SearchResponse,
)
from app.services import conversations as conv_svc
from app.services.ai_settings import resolve_selection

router = APIRouter(tags=["research"])


@router.post("/retrieval/search", response_model=SearchResponse, dependencies=[Depends(RateLimit("default"))])
async def search(body: SearchRequest, ctx: Org, db: DbSession):
    """Somente recuperação (sem LLM): expõe ranks e scores de cada etapa."""
    selection = await resolve_selection(db, ctx.organization_id, body.config_overrides, need_llm=False)
    result = await retrieve(db, ctx.organization_id, body.query, body.filters, selection)
    hits = [
        SearchHit(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            document_title=c.document_title,
            company=c.company_name,
            period=period_label(c.fiscal_year, c.fiscal_period),
            page_start=c.page_start,
            page_end=c.page_end,
            section_title=c.section_title,
            chunk_type=c.chunk_type,
            content=c.content,
            vector_rank=c.vector_rank,
            fts_rank=c.fts_rank,
            fused_score=c.fused_score,
            rerank_score=c.rerank_score,
        )
        for c in result.candidates
    ]
    return SearchResponse(hits=hits, trace=result.trace, timings_ms=result.timings_ms)


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(ctx: Org, db: DbSession, limit: int = Query(default=30, le=100)):
    rows = await db.scalars(
        select(Conversation)
        .where(
            Conversation.organization_id == ctx.organization_id,
            Conversation.user_id == ctx.user.id,
            Conversation.archived_at.is_(None),
        )
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
    )
    return list(rows)


async def _validate_scope(db: DbSession, org_id: uuid.UUID, scope: dict) -> None:
    ids = scope.get("document_ids") or []
    if ids:
        found = await db.scalars(
            select(Document.id).where(
                Document.id.in_(ids), Document.organization_id == org_id, Document.deleted_at.is_(None)
            )
        )
        if len(set(found)) != len(set(ids)):
            raise NotFoundError("One or more documents in the scope were not found")


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(body: ConversationCreate, ctx: Org, db: DbSession):
    scope = body.scope.model_dump(mode="json")
    await _validate_scope(db, ctx.organization_id, scope)
    conv = Conversation(
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        title=body.title or "New research",
        scope=scope,
    )
    db.add(conv)
    await db.commit()
    return conv


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: uuid.UUID, ctx: Org, db: DbSession):
    conv = await conv_svc.get_conversation(db, ctx.organization_id, ctx.user.id, conversation_id)
    messages = await db.scalars(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at)
    )
    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        scope=conv.scope,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=list(messages),
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
async def update_conversation(conversation_id: uuid.UUID, body: ConversationUpdate, ctx: Org, db: DbSession):
    conv = await conv_svc.get_conversation(db, ctx.organization_id, ctx.user.id, conversation_id)
    if body.title:
        conv.title = body.title
    if body.scope is not None:
        scope = body.scope.model_dump(mode="json")
        await _validate_scope(db, ctx.organization_id, scope)
        conv.scope = scope
    await db.commit()
    return conv


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(conversation_id: uuid.UUID, ctx: Org, db: DbSession):
    conv = await conv_svc.get_conversation(db, ctx.organization_id, ctx.user.id, conversation_id)
    conv.archived_at = datetime.now(UTC)
    await db.commit()


@router.post("/conversations/{conversation_id}/messages", dependencies=[Depends(RateLimit("generation"))])
async def post_message(conversation_id: uuid.UUID, body: MessageCreate, ctx: Org, db: DbSession):
    conv = await conv_svc.get_conversation(db, ctx.organization_id, ctx.user.id, conversation_id)
    selection = await resolve_selection(db, ctx.organization_id)  # 503 se provedor ausente
    return StreamingResponse(
        conv_svc.stream_answer(conv.id, ctx.organization_id, ctx.user.id, body.content.strip(), selection),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/messages/{message_id}/trace")
async def message_trace(message_id: uuid.UUID, ctx: Org, db: DbSession):
    msg = await db.scalar(
        select(Message)
        .join(Conversation)
        .where(
            Message.id == message_id,
            Conversation.organization_id == ctx.organization_id,
            Conversation.user_id == ctx.user.id,
        )
    )
    if msg is None:
        raise NotFoundError("Message not found")
    return {"message_id": msg.id, "trace": msg.retrieval_trace}


SUGGESTIONS = {
    MetricType.REVENUE: "What were the main drivers of revenue in {period}?",
    MetricType.NET_INCOME: "How did net income change in {period} and why?",
    MetricType.TOTAL_DEBT: "What is the company's debt position and maturity profile?",
    MetricType.OPERATING_EXPENSES: "Find every mention of operating expenses.",
}


@router.get("/suggested-questions")
async def suggested_questions(ctx: Org, db: DbSession, document_ids: list[uuid.UUID] = Query(default=[])):
    """Sugestões determinísticas a partir do tipo de documento e das métricas extraídas."""
    stmt = select(Document).where(
        Document.organization_id == ctx.organization_id,
        Document.deleted_at.is_(None),
        Document.status == "ready",
    )
    if document_ids:
        stmt = stmt.where(Document.id.in_(document_ids))
    docs = list((await db.scalars(stmt.limit(20))).unique())
    if not docs:
        return {"questions": []}
    period = (
        period_label(docs[0].fiscal_year, docs[0].fiscal_period.value if docs[0].fiscal_period else None)
        or "the latest period"
    )
    metric_types = set(
        await db.scalars(
            select(FinancialMetric.metric_type)
            .where(FinancialMetric.document_id.in_([d.id for d in docs]))
            .distinct()
        )
    )
    questions = ["What risks does management identify?", f"Summarize the financial performance in {period}."]
    questions += [t.format(period=period) for m, t in SUGGESTIONS.items() if m in metric_types]
    years = sorted({d.fiscal_year for d in docs if d.fiscal_year})
    if len(years) >= 2:
        questions.append(f"What changed between {years[-2]} and {years[-1]}?")
    return {"questions": questions[:6]}
