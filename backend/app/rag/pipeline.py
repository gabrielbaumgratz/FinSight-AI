"""Orquestração do RAG online: consulta -> busca híbrida -> rerank -> contexto -> geração.

retrieve() é usado pela API de busca, pela conversa e pela avaliação offline.
answer_stream() emite eventos (meta, token, citations, done) consumidos pelo serviço de
mensagens, que persiste e repassa via SSE.
"""

import asyncio
import hashlib
import json
import re
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import get_store
from app.core.errors import ProviderError
from app.core.telemetry import span
from app.embeddings.providers import get_embedding_provider
from app.generation.citations import ValidationResult, validate_answer
from app.generation.context import BuiltContext, build_context
from app.generation.llm import LLMProvider, LLMRequest, get_fast_llm
from app.generation.prompts import (
    CONDENSE_SYSTEM,
    GROUNDED_SYSTEM,
    MULTI_QUERY_SYSTEM,
    condense_user_message,
    grounded_user_message,
)
from app.models import EmbeddingModel, Organization
from app.models.enums import GroundingStatus
from app.rag.config import FusionMethod, RAGConfig, RetrievalFilters
from app.reranking.rerankers import HeuristicReranker, get_reranker
from app.retrieval.fusion import reciprocal_rank_fusion, weighted_fusion
from app.retrieval.query import ProcessedQuery, process_query, to_tsquery
from app.retrieval.search import (
    Candidate,
    fulltext_search,
    hydrate,
    load_parents,
    vector_search,
)

log = structlog.get_logger(__name__)
INSUFFICIENT_MESSAGE = (
    "The provided documents do not contain sufficient evidence to answer "
    "this question. Try selecting other documents or rephrasing."
)


@dataclass(slots=True)
class AISelection:
    llm: LLMProvider
    embedding_provider: str
    embedding_model: str
    config: RAGConfig


@dataclass(slots=True)
class RetrievalResult:
    query: ProcessedQuery
    candidates: list[Candidate]
    filters_applied: dict
    trace: dict = field(default_factory=dict)
    timings_ms: dict = field(default_factory=dict)


@dataclass(slots=True)
class PipelineEvent:
    type: str
    data: dict


FOLLOW_UP = re.compile(
    r"^\s*(and|what about|how about|same|compared)\b|\b(it|its|they|their|them|that|this|those|these)\b",
    re.I,
)


async def condense_question(
    llm: LLMProvider, history: list[tuple[str, str]], question: str
) -> tuple[str, str]:
    """Reescreve follow-ups como pergunta autônoma. O histórico NUNCA vira evidência (ADR-0005)."""
    if not history:
        return question, "none"
    if llm.is_mock:
        # Sem LLM: só trata como continuação quando há pista de referência ("e em 2023?",
        # "what about debt?"). Perguntas completas seguem sozinhas.
        last_user = next((t for r, t in reversed(history) if r == "user"), "")
        if last_user and FOLLOW_UP.search(question):
            return f"{question} (context: {last_user})", "rule_based"
        return question, "rule_based"
    fast = get_fast_llm(llm)
    out = await fast.complete(
        LLMRequest(system=CONDENSE_SYSTEM, user=condense_user_message(history, question), max_tokens=300)
    )
    return (out.strip() or question)[:1000], f"llm:{fast.model}"


async def multi_queries(llm: LLMProvider, question: str, count: int) -> list[str]:
    if llm.is_mock:
        return []
    fast = get_fast_llm(llm)
    out = await fast.complete(
        LLMRequest(
            system=MULTI_QUERY_SYSTEM, user=f"Question: {question}\nGenerate {count} queries.", max_tokens=300
        )
    )
    return [line.strip("-• ").strip() for line in out.splitlines() if line.strip()][:count]


async def _embedding_model_row(db: AsyncSession, provider: str, model: str) -> EmbeddingModel | None:
    ref = get_embedding_provider(provider, model).ref
    return await db.scalar(
        select(EmbeddingModel).where(
            EmbeddingModel.provider == ref.provider,
            EmbeddingModel.model_name == ref.model_name,
            EmbeddingModel.model_version == ref.model_version,
        )
    )


def _cache_key(
    org_id: uuid.UUID,
    corpus_version: int,
    query: ProcessedQuery,
    filters: RetrievalFilters,
    cfg: RAGConfig,
    emb: str,
) -> str:
    payload = json.dumps(
        {
            "q": query.standalone.lower().strip(),
            "v": query.variants,
            "f": filters.model_dump(mode="json"),
            "c": cfg.fingerprint(),
            "e": emb,
        },
        sort_keys=True,
    )
    return f"rc:{org_id}:{corpus_version}:{hashlib.sha256(payload.encode()).hexdigest()[:32]}"


async def retrieve(
    db: AsyncSession,
    org_id: uuid.UUID,
    question: str,
    filters: RetrievalFilters,
    selection: AISelection,
    *,
    standalone: str | None = None,
    variants: list[str] | None = None,
) -> RetrievalResult:
    cfg = selection.config
    timings: dict[str, float] = {}
    t0 = time.perf_counter()
    query = process_query(question, standalone, rewriting=cfg.query_rewriting, expansion=cfg.query_expansion)
    query.variants = variants or []

    effective = filters.model_copy()
    filter_note = "scope"
    if cfg.metadata_filters_from_query and not filters.fiscal_years and query.fiscal_years:
        effective.fiscal_years = query.fiscal_years
        filter_note = "scope+query_period"

    corpus_version = (
        await db.scalar(select(Organization.corpus_version).where(Organization.id == org_id)) or 0
    )
    emb_key = f"{selection.embedding_provider}/{selection.embedding_model}"
    store = get_store()
    key = _cache_key(org_id, corpus_version, query, effective, cfg, emb_key)
    if cfg.retrieval_cache_ttl and (cached := await store.get(key)):
        data = json.loads(cached)
        candidates = [
            Candidate(
                chunk_id=uuid.UUID(d["chunk_id"]),
                vector_rank=d["vector_rank"],
                fts_rank=d["fts_rank"],
                fused_score=d["fused_score"],
                rerank_score=d["rerank_score"],
            )
            for d in data["candidates"]
        ]
        await hydrate(db, org_id, candidates)
        timings["total"] = (time.perf_counter() - t0) * 1000
        return RetrievalResult(query, candidates, data["filters"], {**data["trace"], "cache": "hit"}, timings)

    model_row = await _embedding_model_row(db, selection.embedding_provider, selection.embedding_model)
    texts = [query.search_text, *query.variants]
    vector_lists: list[list[Candidate]] = []
    fts_lists: list[list[Candidate]] = []
    fallbacks: list[str] = []

    async def run_search(flt: RetrievalFilters) -> None:
        vector_lists.clear()
        fts_lists.clear()
        if cfg.use_vector and model_row is not None:
            with span("rag.retrieve.vector", queries=len(texts)):
                provider = get_embedding_provider(selection.embedding_provider, selection.embedding_model)
                vectors = await asyncio.to_thread(lambda: [provider.embed_query(t) for t in texts])
                for vec in vectors:
                    vector_lists.append(
                        await vector_search(
                            db, org_id, flt, model_row.id, model_row.dimensions, vec, cfg.vector_top_k
                        )
                    )
        if cfg.use_fts and cfg.fts_top_k:
            with span("rag.retrieve.fulltext"):
                for i, t in enumerate(texts):
                    terms = process_query(t).keywords + (query.expansions if i == 0 else [])
                    tsq = to_tsquery(terms)
                    if tsq:
                        fts_lists.append(await fulltext_search(db, org_id, flt, tsq, cfg.fts_top_k))

    t1 = time.perf_counter()
    await run_search(effective)
    if effective != filters and not any(vector_lists + fts_lists):
        # Período da pergunta não bateu com nenhum documento: busca só no escopo.
        fallbacks.append("query_period_filter_removed")
        effective, filter_note = filters, "scope"
        await run_search(effective)
    timings["search"] = (time.perf_counter() - t1) * 1000
    if model_row is None:
        fallbacks.append("no_embeddings_for_model")

    if cfg.fusion == FusionMethod.WEIGHTED:
        fused = weighted_fusion(vector_lists, fts_lists, cfg.vector_weight)
    else:
        fused = reciprocal_rank_fusion(vector_lists + fts_lists, cfg.rrf_k)
    candidates = fused[: cfg.candidates_to_rerank]
    await hydrate(db, org_id, candidates)

    t2 = time.perf_counter()
    reranker_name = cfg.reranker
    try:
        reranker = get_reranker(cfg.reranker)
        with span("rag.rerank", reranker=reranker.name, candidates=len(candidates)):
            candidates = await asyncio.to_thread(reranker.rerank, query, candidates)
    except ProviderError as exc:
        # Fallback explícito, registrado no trace e exibido na UI — nunca silencioso.
        log.warning("reranker_fallback", reranker=cfg.reranker, error=str(exc))
        fallbacks.append(f"reranker:{cfg.reranker}->heuristic")
        reranker_name = "heuristic"
        candidates = HeuristicReranker().rerank(query, candidates)
    timings["rerank"] = (time.perf_counter() - t2) * 1000
    timings["total"] = (time.perf_counter() - t0) * 1000

    trace = {
        "query": query.trace(),
        "filters": effective.model_dump(mode="json"),
        "filter_source": filter_note,
        "embedding_model": emb_key,
        "reranker": reranker_name,
        "vector_lists": [len(v) for v in vector_lists],
        "fts_lists": [len(f) for f in fts_lists],
        "fused_candidates": len(fused),
        "fallbacks": fallbacks,
        "cache": "miss",
        "config": cfg.model_dump(mode="json"),
    }
    if cfg.retrieval_cache_ttl and candidates:
        await store.set(
            key,
            json.dumps(
                {
                    "candidates": [c.trace() for c in candidates],
                    "filters": effective.model_dump(mode="json"),
                    "trace": trace,
                }
            ),
            cfg.retrieval_cache_ttl,
        )
    return RetrievalResult(query, candidates, effective.model_dump(mode="json"), trace, timings)


def min_score_for(cfg: RAGConfig, reranker_name: str) -> float:
    if cfg.min_rerank_score is not None:
        return cfg.min_rerank_score
    return {"heuristic": HeuristicReranker.default_threshold}.get(reranker_name, 0.05)


async def assemble_context(
    db: AsyncSession, org_id: uuid.UUID, result: RetrievalResult, cfg: RAGConfig
) -> BuiltContext:
    parent_ids = list({c.parent_id for c in result.candidates if c.parent_id})
    parents = await load_parents(db, org_id, parent_ids) if cfg.parent_expansion else {}
    return build_context(
        result.candidates,
        parents,
        token_budget=cfg.context_token_budget,
        max_sources=cfg.final_sources,
        min_score=min_score_for(cfg, result.trace["reranker"]),
        max_chunks_per_page=cfg.max_chunks_per_page,
        dedup_threshold=cfg.dedup_threshold,
        parent_expansion=cfg.parent_expansion,
    )


async def answer_stream(
    db: AsyncSession,
    org_id: uuid.UUID,
    question: str,
    history: list[tuple[str, str]],
    filters: RetrievalFilters,
    selection: AISelection,
) -> AsyncIterator[PipelineEvent]:
    cfg, llm = selection.config, selection.llm
    started = time.perf_counter()
    standalone, condense_mode = await condense_question(llm, history[-cfg.history_turns * 2 :], question)
    variants = await multi_queries(llm, standalone, cfg.multi_query_count) if cfg.multi_query else []
    result = await retrieve(
        db, org_id, question, filters, selection, standalone=standalone, variants=variants
    )
    context = await assemble_context(db, org_id, result, cfg)
    trace = {
        **result.trace,
        "condense": condense_mode,
        "timings_ms": result.timings_ms,
        "candidates": [c.trace() for c in result.candidates],
        "context": {
            "sources": len(context.sources),
            "tokens": context.token_count,
            "dropped": context.dropped,
        },
    }
    yield PipelineEvent(
        "meta",
        {
            "retrieval": {
                "candidates": len(result.candidates),
                "sources": len(context.sources),
                "fallbacks": result.trace["fallbacks"],
                "standalone_question": standalone,
            },
            "provider": {"llm": f"{llm.provider}/{llm.model}", "is_mock": llm.is_mock},
            "trace": trace,
        },
    )

    if not context.sources:
        validation = ValidationResult(
            text=INSUFFICIENT_MESSAGE,
            cited_markers=[],
            invalid_markers=[],
            status=GroundingStatus.INSUFFICIENT_EVIDENCE,
        )
        yield PipelineEvent("token", {"text": INSUFFICIENT_MESSAGE})
        yield PipelineEvent(
            "final",
            {
                "validation": validation,
                "context": context,
                "usage": None,
                "latency_ms": _ms(started),
                "trace": trace,
            },
        )
        return

    note = None
    if "query_period_filter_removed" in result.trace["fallbacks"]:
        years = ", ".join(str(y) for y in result.query.fiscal_years)
        note = (
            f"No document in scope is tagged with the requested period ({years}). The "
            "sources below come from other periods; only answer if a source explicitly "
            "reports the requested period."
        )
    request = LLMRequest(
        system=GROUNDED_SYSTEM,
        user=grounded_user_message(standalone, context.render(), note),
        max_tokens=cfg.answer_max_tokens,
    )
    parts: list[str] = []
    with span("rag.generate", provider=llm.provider, model=llm.model):
        async for chunk in llm.stream(request):
            parts.append(chunk)
            yield PipelineEvent("token", {"text": chunk})
    validation = validate_answer("".join(parts), context.by_marker())
    yield PipelineEvent(
        "final",
        {
            "validation": validation,
            "context": context,
            "usage": request.usage,
            "latency_ms": _ms(started),
            "trace": trace,
        },
    )


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
