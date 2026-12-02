"""Montagem de contexto: dedup, diversidade, expansão para o pai, orçamento de tokens.

Cada fonte recebe um marcador S1..Sn. O mapa marcador -> chunk fica só no servidor.
"""

import re
import uuid
from dataclasses import dataclass, field

from app.chunking.context import period_label
from app.chunking.tokens import count_tokens
from app.ingestion.injection import neutralize_markup
from app.retrieval.search import Candidate


@dataclass(slots=True)
class Source:
    marker: str
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    company: str | None
    period: str | None
    page_start: int | None
    page_end: int | None
    section_title: str | None
    text: str  # texto enviado ao LLM (pode ser o pai expandido)
    excerpt: str  # trecho do filho, mostrado como citação
    rerank_score: float | None
    expanded_to_parent: bool = False
    injection_flagged: bool = False

    def render(self) -> str:
        attrs = {
            "id": self.marker,
            "document": self.document_title,
            "company": self.company,
            "period": self.period,
            "section": self.section_title,
            "page": (
                f"{self.page_start}"
                if self.page_start == self.page_end
                else f"{self.page_start}-{self.page_end}"
            )
            if self.page_start
            else None,
        }
        attr_text = " ".join(f'{k}="{_attr(v)}"' for k, v in attrs.items() if v)
        return f"<source {attr_text}>\n{neutralize_markup(self.text)}\n</source>"


@dataclass(slots=True)
class BuiltContext:
    sources: list[Source]
    token_count: int
    dropped: dict = field(default_factory=dict)

    def by_marker(self) -> dict[str, Source]:
        return {s.marker: s for s in self.sources}

    def render(self) -> str:
        return "\n\n".join(s.render() for s in self.sources)


def _attr(value: str) -> str:
    return re.sub(r'["<>\n]', " ", str(value))[:150]


def _shingles(text: str, n: int = 5) -> set[str]:
    words = re.findall(r"\w+", text.lower())
    return {" ".join(words[i : i + n]) for i in range(max(len(words) - n + 1, 1))}


def _overlap(a: set[str], b: set[str]) -> float:
    return len(a & b) / max(min(len(a), len(b)), 1)


def build_context(
    candidates: list[Candidate],
    parents: dict[uuid.UUID, dict],
    *,
    token_budget: int,
    max_sources: int,
    min_score: float,
    max_chunks_per_page: int,
    dedup_threshold: float,
    parent_expansion: bool,
) -> BuiltContext:
    dropped = {"below_threshold": 0, "duplicate": 0, "page_cap": 0, "budget": 0}
    kept: list[Candidate] = []
    shingles: list[set[str]] = []
    per_page: dict[tuple, int] = {}
    for c in candidates:
        if c.rerank_score is not None and c.rerank_score < min_score:
            dropped["below_threshold"] += 1
            continue
        sh = _shingles(c.content)
        if any(_overlap(sh, s) >= dedup_threshold for s in shingles):
            dropped["duplicate"] += 1
            continue
        page_key = (c.document_id, c.page_start)
        if per_page.get(page_key, 0) >= max_chunks_per_page:
            dropped["page_cap"] += 1
            continue
        per_page[page_key] = per_page.get(page_key, 0) + 1
        kept.append(c)
        shingles.append(sh)
        if len(kept) >= max_sources:
            break

    # Expansão para o pai quando >= 2 irmãos foram selecionados e cabe no orçamento.
    siblings: dict[uuid.UUID, list[Candidate]] = {}
    for c in kept:
        if c.parent_id:
            siblings.setdefault(c.parent_id, []).append(c)

    sources: list[Source] = []
    used = 0
    consumed_parents: set[uuid.UUID] = set()
    for c in kept:
        text, expanded = c.content, False
        page_start, page_end = c.page_start, c.page_end
        group = siblings.get(c.parent_id or uuid.UUID(int=0), [])
        if parent_expansion and c.parent_id in parents and len(group) >= 2:
            if c.parent_id in consumed_parents:
                continue
            parent = parents[c.parent_id]
            if used + parent["token_count"] <= token_budget:
                text, expanded = parent["content"], True
                page_start, page_end = parent["page_start"], parent["page_end"]
                consumed_parents.add(c.parent_id)
        tokens = count_tokens(text) + 40
        if used + tokens > token_budget:
            dropped["budget"] += 1
            continue
        used += tokens
        sources.append(
            Source(
                marker="",
                chunk_id=c.chunk_id,
                document_id=c.document_id,
                document_title=c.document_title,
                company=c.company_name,
                period=period_label(c.fiscal_year, c.fiscal_period),
                page_start=page_start,
                page_end=page_end,
                section_title=c.section_title,
                text=text,
                excerpt=c.content,
                rerank_score=c.rerank_score,
                expanded_to_parent=expanded,
                injection_flagged=bool(c.metadata.get("injection_signals")),
            )
        )

    # Ordem cronológica de leitura: documento -> período -> página.
    sources.sort(key=lambda s: (s.company or "", s.period or "", s.document_title, s.page_start or 0))
    for i, s in enumerate(sources, start=1):
        s.marker = f"S{i}"
    return BuiltContext(sources=sources, token_count=used, dropped=dropped)
