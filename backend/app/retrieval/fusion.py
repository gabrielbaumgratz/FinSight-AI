"""Fusão de listas ranqueadas: Reciprocal Rank Fusion (padrão) e soma ponderada (ADR-0003)."""

import uuid

from app.retrieval.search import Candidate


def _merge(lists: list[list[Candidate]]) -> dict[uuid.UUID, Candidate]:
    merged: dict[uuid.UUID, Candidate] = {}
    for candidates in lists:
        for c in candidates:
            m = merged.setdefault(c.chunk_id, Candidate(chunk_id=c.chunk_id))
            if c.vector_rank is not None and (m.vector_rank is None or c.vector_rank < m.vector_rank):
                m.vector_rank, m.vector_score = c.vector_rank, c.vector_score
            if c.fts_rank is not None and (m.fts_rank is None or c.fts_rank < m.fts_rank):
                m.fts_rank, m.fts_score = c.fts_rank, c.fts_score
    return merged


def reciprocal_rank_fusion(ranked_lists: list[list[Candidate]], k: int = 60) -> list[Candidate]:
    """score(d) = Σ_listas 1 / (k + rank_lista(d)). Listas de múltiplas consultas somam."""
    scores: dict[uuid.UUID, float] = {}
    for candidates in ranked_lists:
        for rank, c in enumerate(candidates, start=1):
            scores[c.chunk_id] = scores.get(c.chunk_id, 0.0) + 1.0 / (k + rank)
    merged = _merge(ranked_lists)
    for cid, cand in merged.items():
        cand.fused_score = scores[cid]
    return sorted(merged.values(), key=lambda c: (-c.fused_score, str(c.chunk_id)))


def weighted_fusion(
    vector_lists: list[list[Candidate]], fts_lists: list[list[Candidate]], vector_weight: float = 0.6
) -> list[Candidate]:
    """Normaliza (min-max) cada lista e soma com pesos. Alternativa para avaliação."""

    def norm(lists: list[list[Candidate]], attr: str) -> dict[uuid.UUID, float]:
        out: dict[uuid.UUID, float] = {}
        for candidates in lists:
            values = [getattr(c, attr) for c in candidates if getattr(c, attr) is not None]
            if not values:
                continue
            lo, hi = min(values), max(values)
            for c in candidates:
                v = getattr(c, attr)
                score = 1.0 if hi == lo else (v - lo) / (hi - lo)
                out[c.chunk_id] = max(out.get(c.chunk_id, 0.0), score)
        return out

    v, f = norm(vector_lists, "vector_score"), norm(fts_lists, "fts_score")
    merged = _merge(vector_lists + fts_lists)
    for cid, cand in merged.items():
        cand.fused_score = vector_weight * v.get(cid, 0.0) + (1 - vector_weight) * f.get(cid, 0.0)
    return sorted(merged.values(), key=lambda c: (-c.fused_score, str(c.chunk_id)))
