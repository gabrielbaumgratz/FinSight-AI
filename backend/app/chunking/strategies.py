"""Estratégias de chunking: fixa, com sobreposição, por heading e semântica.

Todas trabalham sobre "unidades" (sentenças com página de origem), o que preserva
a página de cada chunk mesmo quando ele atravessa páginas.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.chunking.base import ChunkDraft, ChunkingConfig
from app.chunking.tokens import count_tokens, split_sentences, split_to_fit
from app.ingestion.types import Block, BlockKind
from app.models.enums import ChunkType


@dataclass(slots=True)
class Unit:
    text: str
    page: int | None
    section_path: list[str]
    tokens: int
    starts_section: bool = False


def to_units(blocks: list[Block], max_unit_tokens: int) -> list[Unit]:
    units: list[Unit] = []
    for b in blocks:
        if b.kind == BlockKind.HEADING:
            units.append(Unit(b.text, b.page, b.section_path, count_tokens(b.text), True))
            continue
        for sentence in split_sentences(b.text):
            for piece in split_to_fit(sentence, max_unit_tokens):
                units.append(Unit(piece, b.page, b.section_path, count_tokens(piece)))
    return units


def _draft(units: list[Unit]) -> ChunkDraft:
    text_ends_heading = False
    pages = [u.page for u in units if u.page is not None]
    # O título da seção fica em linha própria, separado do texto que ele abre.
    text = ""
    for u in units:
        sep = "" if not text else ("\n" if u.starts_section or text_ends_heading else " ")
        text += sep + u.text
        text_ends_heading = u.starts_section
    return ChunkDraft(
        content=text,
        chunk_type=ChunkType.TEXT,
        page_start=min(pages) if pages else None,
        page_end=max(pages) if pages else None,
        section_path=list(units[-1].section_path),
        token_count=count_tokens(text),
    )


def _pack(
    units: list[Unit], size: int, overlap: int, boundary: Callable[[Unit], bool] = lambda u: False
) -> list[ChunkDraft]:
    """Empacota unidades em janelas <= size tokens com sobreposição aproximada `overlap`."""
    chunks: list[ChunkDraft] = []
    window: list[Unit] = []
    tokens = 0
    for unit in units:
        if window and (tokens + unit.tokens > size or boundary(unit)):
            chunks.append(_draft(window))
            carry: list[Unit] = []
            if overlap and not boundary(unit):
                carried = 0
                for prev in reversed(window):
                    if carried + prev.tokens > overlap:
                        break
                    carry.insert(0, prev)
                    carried += prev.tokens
            window, tokens = carry, sum(u.tokens for u in carry)
        window.append(unit)
        tokens += unit.tokens
    if window:
        chunks.append(_draft(window))
    return chunks


class FixedChunker:
    """Janelas de tamanho fixo ignorando a estrutura (baseline). overlap=0 => sem sobreposição."""

    def chunk(self, blocks: list[Block], config: ChunkingConfig) -> list[ChunkDraft]:
        units = to_units(blocks, config.child_tokens)
        return _pack(units, config.child_tokens, config.child_overlap)


class HeadingAwareChunker:
    """Não cruza fronteiras de seção; o heading inicia um novo chunk."""

    def chunk(self, blocks: list[Block], config: ChunkingConfig) -> list[ChunkDraft]:
        units = to_units(blocks, config.child_tokens)
        return _pack(units, config.child_tokens, config.child_overlap, boundary=lambda u: u.starts_section)


class SemanticChunker:
    """Corta onde a distância entre sentenças vizinhas passa do percentil configurado.

    Recebe uma função de embedding (lista de textos -> matriz), injetada pelo pipeline.
    """

    def __init__(self, embed: Callable[[list[str]], list[list[float]]]) -> None:
        self.embed = embed

    def chunk(self, blocks: list[Block], config: ChunkingConfig) -> list[ChunkDraft]:
        units = to_units(blocks, config.child_tokens)
        if len(units) < 3:
            return _pack(units, config.child_tokens, 0)
        vectors = np.asarray(self.embed([u.text for u in units]), dtype=np.float32)
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-9
        distances = 1 - np.sum(vectors[:-1] * vectors[1:], axis=1)
        threshold = float(np.percentile(distances, config.semantic_percentile))
        breaks = {i + 1 for i, d in enumerate(distances) if d > threshold}
        chunks: list[ChunkDraft] = []
        segment: list[Unit] = []
        for i, unit in enumerate(units):
            if segment and (i in breaks or unit.starts_section):
                chunks.extend(_pack(segment, config.child_tokens, 0))
                segment = []
            segment.append(unit)
        if segment:
            chunks.extend(_pack(segment, config.child_tokens, 0))
        # Junta pedaços muito pequenos ao anterior da mesma seção.
        merged: list[ChunkDraft] = []
        for c in chunks:
            prev = merged[-1] if merged else None
            if (
                prev
                and c.token_count < config.child_tokens // 4
                and prev.section_path == c.section_path
                and prev.token_count + c.token_count <= config.child_tokens
            ):
                prev.content = f"{prev.content} {c.content}"
                prev.token_count = count_tokens(prev.content)
                prev.page_end = c.page_end or prev.page_end
            else:
                merged.append(c)
        return merged


def split_table(block: Block, max_tokens: int) -> list[ChunkDraft]:
    """Tabela vira chunk próprio; se for grande, divide por linhas repetindo o cabeçalho."""
    all_lines = [line for line in block.text.split("\n") if line.strip()]
    caption = [line for line in all_lines if not line.strip().startswith("|")]
    lines = [line for line in all_lines if line.strip().startswith("|")]
    table_header = (
        lines[:2] if len(lines) > 1 and set(lines[1].replace("|", "").strip()) <= set("-: ") else lines[:1]
    )
    body = lines[len(table_header) :]
    header = caption + table_header
    parts: list[list[str]] = []
    current: list[str] = []
    for row in body:
        if current and count_tokens("\n".join(header + current + [row])) > max_tokens:
            parts.append(current)
            current = []
        current.append(row)
    if current or not parts:
        parts.append(current)
    return [
        ChunkDraft(
            content="\n".join(header + rows),
            chunk_type=ChunkType.TABLE,
            page_start=block.page,
            page_end=block.page,
            section_path=list(block.section_path),
            token_count=count_tokens("\n".join(header + rows)),
        )
        for rows in parts
    ]
