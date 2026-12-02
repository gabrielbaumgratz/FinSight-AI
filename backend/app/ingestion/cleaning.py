"""Limpeza e normalização: cabeçalhos/rodapés repetidos, hifenização, unicode, espaços.

Também atribui section_path a cada bloco a partir dos headings.
"""

import re
import unicodedata
from collections import Counter

from app.ingestion.types import Block, BlockKind, ParsedDocument

_PAGE_NUMBER = re.compile(r"^(page\s*)?\d{1,4}(\s*(of|/)\s*\d{1,4})?$", re.I)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "")  # soft hyphen
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # de-hifenização em quebra de linha
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def _paragraph_text(text: str) -> str:
    # Dentro de parágrafos, quebras simples viram espaço (layout de PDF).
    return re.sub(r"(?<!\n)\n(?!\n)", " ", text)


def remove_repeated_lines(doc: ParsedDocument, min_ratio: float = 0.5) -> int:
    """Remove blocos curtos que se repetem em >= min_ratio das páginas (cabeçalho/rodapé)."""
    pages = {b.page for b in doc.blocks if b.page is not None}
    if len(pages) < 3:
        return 0
    key = lambda t: re.sub(r"\d+", "#", " ".join(t.split()).lower())  # noqa: E731
    counts = Counter()
    for page in pages:
        seen = {
            key(b.text)
            for b in doc.blocks
            if b.page == page and b.kind != BlockKind.TABLE and len(b.text) <= 120
        }
        counts.update(seen)
    repeated = {k for k, c in counts.items() if c / len(pages) >= min_ratio}
    before = len(doc.blocks)
    doc.blocks = [
        b
        for b in doc.blocks
        if b.kind == BlockKind.TABLE or not (key(b.text) in repeated or _PAGE_NUMBER.match(b.text.strip()))
    ]
    return before - len(doc.blocks)


def assign_sections(blocks: list[Block]) -> None:
    stack: list[tuple[int, str]] = []
    for block in blocks:
        if block.kind == BlockKind.HEADING:
            while stack and stack[-1][0] >= block.level:
                stack.pop()
            stack.append((block.level, block.text))
        block.section_path = [title for _, title in stack]


def clean_document(doc: ParsedDocument) -> ParsedDocument:
    remove_repeated_lines(doc)
    cleaned = []
    for b in doc.blocks:
        text = normalize_text(b.text)
        if b.kind == BlockKind.PARAGRAPH:
            text = _paragraph_text(text)
        if text:
            b.text = text
            cleaned.append(b)
    doc.blocks = cleaned
    for page in doc.pages:
        page.text = normalize_text(page.text)
    assign_sections(doc.blocks)
    return doc
