"""Busca vetorial e full-text no PostgreSQL com filtro de organização dentro do SQL.

O predicado de tenant e de versão corrente é montado em um único lugar (_base_where)
e usado pelas duas buscas, para que nenhuma delas possa esquecer o isolamento.
"""

import uuid
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.config import RetrievalFilters


@dataclass(slots=True)
class Candidate:
    chunk_id: uuid.UUID
    vector_rank: int | None = None
    vector_score: float | None = None
    fts_rank: int | None = None
    fts_score: float | None = None
    fused_score: float = 0.0
    rerank_score: float | None = None
    # Preenchidos por hydrate()
    document_id: uuid.UUID | None = None
    document_title: str = ""
    company_name: str | None = None
    document_type: str | None = None
    fiscal_year: int | None = None
    fiscal_period: str | None = None
    parent_id: uuid.UUID | None = None
    content: str = ""
    contextualized_content: str = ""
    section_title: str | None = None
    section_path: list[str] = field(default_factory=list)
    page_start: int | None = None
    page_end: int | None = None
    chunk_type: str = "text"
    token_count: int = 0
    content_hash: str = ""
    metadata: dict = field(default_factory=dict)

    def trace(self) -> dict:
        return {
            "chunk_id": str(self.chunk_id),
            "document_id": str(self.document_id),
            "page": self.page_start,
            "vector_rank": self.vector_rank,
            "fts_rank": self.fts_rank,
            "fused_score": round(self.fused_score, 6),
            "rerank_score": None if self.rerank_score is None else round(self.rerank_score, 4),
        }


def _base_where(org_id: uuid.UUID, filters: RetrievalFilters, params: dict) -> str:
    params["org_id"] = org_id
    clauses = [
        "c.organization_id = :org_id",
        "d.organization_id = :org_id",
        "d.deleted_at IS NULL",
        "d.status = 'ready'",
        "c.version_id = d.current_version_id",
        "c.level = 'child'",
    ]
    if filters.document_ids:
        params["doc_ids"] = [uuid.UUID(str(x)) for x in filters.document_ids]
        clauses.append("c.document_id = ANY(:doc_ids)")
    if filters.company_ids:
        params["company_ids"] = [uuid.UUID(str(x)) for x in filters.company_ids]
        clauses.append("d.company_id = ANY(:company_ids)")
    if filters.document_types:
        params["doc_types"] = list(filters.document_types)
        clauses.append("d.document_type = ANY(:doc_types)")
    if filters.fiscal_years:
        params["years"] = list(filters.fiscal_years)
        clauses.append("d.fiscal_year = ANY(:years)")
    if filters.fiscal_periods:
        params["periods"] = list(filters.fiscal_periods)
        clauses.append("d.fiscal_period = ANY(:periods)")
    return " AND ".join(clauses)


_ITERATIVE_SCAN: bool | None = None


async def _supports_iterative_scan(db: AsyncSession) -> bool:
    global _ITERATIVE_SCAN
    if _ITERATIVE_SCAN is None:
        version = await db.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        parts = tuple(int(p) for p in str(version or "0.0").split(".")[:2])
        _ITERATIVE_SCAN = parts >= (0, 8)
    return _ITERATIVE_SCAN


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.7f}" for v in vector) + "]"


async def vector_search(
    db: AsyncSession,
    org_id: uuid.UUID,
    filters: RetrievalFilters,
    embedding_model_id: uuid.UUID,
    dimensions: int,
    query_vector: list[float],
    top_k: int,
) -> list[Candidate]:
    params: dict = {"model_id": embedding_model_id, "qv": vector_literal(query_vector), "k": top_k}
    where = _base_where(org_id, filters, params)
    dims = int(dimensions)
    # A expressão (embedding::vector(D)) e o filtro por modelo batem com o índice parcial.
    # where vem de cláusulas fixas; todos os valores são parâmetros vinculados.
    sql = f"""
        SELECT c.id, (e.embedding::vector({dims}) <=> CAST(:qv AS vector({dims}))) AS distance
        FROM chunk_embeddings e
        JOIN document_chunks c ON c.id = e.chunk_id
        JOIN documents d ON d.id = c.document_id
        WHERE e.embedding_model_id = :model_id AND e.organization_id = :org_id AND {where}
        ORDER BY e.embedding::vector({dims}) <=> CAST(:qv AS vector({dims}))
        LIMIT :k
    """
    # pgvector >= 0.8: com filtros seletivos, o índice HNSW continua a varredura até preencher
    # o LIMIT (iterative scan). Versões antigas reservam o prefixo "hnsw." e rejeitam o nome.
    if await _supports_iterative_scan(db):
        await db.execute(text("SELECT set_config('hnsw.iterative_scan', 'relaxed_order', true)"))
    rows = (await db.execute(text(sql), params)).all()
    return [
        Candidate(chunk_id=r.id, vector_rank=i + 1, vector_score=1 - float(r.distance))
        for i, r in enumerate(rows)
    ]


async def fulltext_search(
    db: AsyncSession, org_id: uuid.UUID, filters: RetrievalFilters, tsquery: str, top_k: int
) -> list[Candidate]:
    params: dict = {"tsq": tsquery, "k": top_k}
    where = _base_where(org_id, filters, params)
    sql = f"""
        SELECT c.id, ts_rank_cd(c.search_vector, q, 32) AS score
        FROM document_chunks c
        JOIN documents d ON d.id = c.document_id,
             to_tsquery('english', :tsq) q
        WHERE c.search_vector @@ q AND {where}
        ORDER BY score DESC
        LIMIT :k
    """
    rows = (await db.execute(text(sql), params)).all()
    return [Candidate(chunk_id=r.id, fts_rank=i + 1, fts_score=float(r.score)) for i, r in enumerate(rows)]


async def hydrate(db: AsyncSession, org_id: uuid.UUID, candidates: list[Candidate]) -> None:
    """Carrega conteúdo e metadados; filtra de novo por organização (defesa em profundidade)."""
    if not candidates:
        return
    rows = (
        await db.execute(
            text("""
        SELECT c.id, c.document_id, c.parent_id, c.content, c.contextualized_content,
               c.section_title, c.section_path, c.page_start, c.page_end, c.chunk_type,
               c.token_count, c.content_hash, c.metadata,
               d.title, d.document_type, d.fiscal_year, d.fiscal_period, co.name AS company
        FROM document_chunks c
        JOIN documents d ON d.id = c.document_id
        LEFT JOIN companies co ON co.id = d.company_id
        WHERE c.id = ANY(:ids) AND c.organization_id = :org_id
    """),
            {"ids": [c.chunk_id for c in candidates], "org_id": org_id},
        )
    ).all()
    by_id = {r.id: r for r in rows}
    for c in candidates:
        r = by_id.get(c.chunk_id)
        if r is None:
            continue
        c.document_id, c.parent_id = r.document_id, r.parent_id
        c.content, c.contextualized_content = r.content, r.contextualized_content
        c.section_title, c.section_path = r.section_title, list(r.section_path or [])
        c.page_start, c.page_end, c.chunk_type = r.page_start, r.page_end, r.chunk_type
        c.token_count, c.content_hash, c.metadata = r.token_count, r.content_hash, r.metadata or {}
        c.document_title, c.document_type = r.title, r.document_type
        c.fiscal_year, c.fiscal_period, c.company_name = r.fiscal_year, r.fiscal_period, r.company
    candidates[:] = [c for c in candidates if c.document_id is not None]


async def load_parents(
    db: AsyncSession, org_id: uuid.UUID, parent_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict]:
    if not parent_ids:
        return {}
    rows = (
        await db.execute(
            text("""
        SELECT id, content, token_count, page_start, page_end, section_title
        FROM document_chunks WHERE id = ANY(:ids) AND organization_id = :org_id
    """),
            {"ids": parent_ids, "org_id": org_id},
        )
    ).all()
    return {r.id: r._asdict() for r in rows}
