"""Construção pai-filho: pais por seção (<= parent_tokens), filhos pela estratégia escolhida.

Filhos são as unidades de busca; pais dão contexto amplo na montagem do prompt.
Com table_aware, tabelas nunca são misturadas com texto nem cortadas no meio de linha.
"""

from collections.abc import Callable

from app.chunking.base import ChunkDraft, ChunkingConfig, ChunkStrategy, pages_of
from app.chunking.strategies import (
    FixedChunker,
    HeadingAwareChunker,
    SemanticChunker,
    split_table,
)
from app.chunking.tokens import count_tokens
from app.ingestion.types import Block, BlockKind
from app.models.enums import ChunkType


def _group_parents(blocks: list[Block], parent_tokens: int) -> list[list[Block]]:
    groups: list[list[Block]] = []
    current: list[Block] = []
    tokens = 0
    for block in blocks:
        t = count_tokens(block.text)
        new_section = block.kind == BlockKind.HEADING and block.level <= 2
        if current and (tokens + t > parent_tokens or new_section):
            groups.append(current)
            current, tokens = [], 0
        current.append(block)
        tokens += t
    if current:
        groups.append(current)
    return groups


def get_chunker(config: ChunkingConfig, embed: Callable[[list[str]], list[list[float]]] | None = None):
    if config.strategy in (ChunkStrategy.FIXED, ChunkStrategy.FIXED_OVERLAP):
        return FixedChunker()
    if config.strategy == ChunkStrategy.SEMANTIC:
        if embed is None:
            raise ValueError("Semantic chunking requires an embedding function")
        return SemanticChunker(embed)
    return HeadingAwareChunker()


def build_hierarchy(
    blocks: list[Block], config: ChunkingConfig, embed: Callable[[list[str]], list[list[float]]] | None = None
) -> list[ChunkDraft]:
    chunker = get_chunker(config, embed)
    parents: list[ChunkDraft] = []
    for group in _group_parents(blocks, config.parent_tokens):
        text_blocks = [b for b in group if not (config.table_aware and b.kind == BlockKind.TABLE)]
        children: list[ChunkDraft] = []
        if text_blocks:
            children.extend(chunker.chunk(text_blocks, config))
        if config.table_aware:
            for table in (b for b in group if b.kind == BlockKind.TABLE):
                children.extend(split_table(table, config.table_max_tokens))
        children = [c for c in children if c.content.strip()]
        if not children:
            continue
        children.sort(key=lambda c: c.page_start or 0)
        content = "\n\n".join(b.text for b in group)
        start, end = pages_of(group)
        has_table = any(b.kind == BlockKind.TABLE for b in group)
        parents.append(
            ChunkDraft(
                content=content,
                chunk_type=ChunkType.TABLE if has_table and not text_blocks else ChunkType.TEXT,
                page_start=start,
                page_end=end,
                section_path=list(group[-1].section_path or group[0].section_path),
                token_count=count_tokens(content),
                children=children,
            )
        )
    return parents
