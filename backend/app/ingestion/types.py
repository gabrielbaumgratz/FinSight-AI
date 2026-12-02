"""Representação intermediária de um documento extraído, independente do formato."""

from dataclasses import dataclass, field
from enum import StrEnum


class BlockKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TABLE = "table"


@dataclass(slots=True)
class Block:
    """Unidade estrutural com página de origem. page=None quando o formato não tem páginas."""

    kind: BlockKind
    text: str
    page: int | None
    level: int = 0  # nível do heading (1 = mais alto)
    section_path: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PageText:
    number: int
    text: str
    label: str | None = None
    ocr_used: bool = False


@dataclass(slots=True)
class ParsedDocument:
    blocks: list[Block]
    pages: list[PageText]
    page_count: int | None
    raw_metadata: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n\n".join(b.text for b in self.blocks)
