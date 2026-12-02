"""Tipos e configuração de chunking."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, Field, model_validator

from app.ingestion.types import Block
from app.models.enums import ChunkType


class ChunkStrategy(StrEnum):
    FIXED = "fixed"
    FIXED_OVERLAP = "fixed_overlap"
    HEADING_AWARE = "heading_aware"
    SEMANTIC = "semantic"


class ChunkingConfig(BaseModel):
    strategy: ChunkStrategy = ChunkStrategy.HEADING_AWARE
    child_tokens: int = Field(default=350, ge=50, le=2000)
    child_overlap: int = Field(default=50, ge=0, le=500)
    parent_tokens: int = Field(default=1500, ge=200, le=8000)
    table_aware: bool = True
    table_max_tokens: int = Field(default=800, ge=100, le=4000)
    semantic_percentile: float = Field(default=85.0, ge=50, le=99)

    @model_validator(mode="after")
    def _check(self) -> "ChunkingConfig":
        if self.child_overlap >= self.child_tokens:
            raise ValueError("child_overlap must be smaller than child_tokens")
        if self.parent_tokens < self.child_tokens:
            raise ValueError("parent_tokens must be >= child_tokens")
        if self.strategy == ChunkStrategy.FIXED:
            self.child_overlap = 0
        return self


@dataclass(slots=True)
class ChunkDraft:
    content: str
    chunk_type: ChunkType
    page_start: int | None
    page_end: int | None
    section_path: list[str]
    token_count: int
    children: list["ChunkDraft"] = field(default_factory=list)

    @property
    def section_title(self) -> str | None:
        return self.section_path[-1] if self.section_path else None


class Chunker(Protocol):
    """Gera chunks filhos a partir dos blocos de um pai (nunca cruzam o pai)."""

    def chunk(self, blocks: list[Block], config: ChunkingConfig) -> list[ChunkDraft]: ...


def pages_of(blocks: list[Block]) -> tuple[int | None, int | None]:
    pages = [b.page for b in blocks if b.page is not None]
    return (min(pages), max(pages)) if pages else (None, None)
