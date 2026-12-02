"""Extração de DOCX com python-docx, preservando a ordem de parágrafos e tabelas.

DOCX não tem páginas fixas: page=None (nunca inventamos números de página).
"""

import io
import re

import docx
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.ingestion.types import Block, BlockKind, ParsedDocument

_HEADING = re.compile(r"^(heading|título|titulo)\s*(\d)?", re.I)


def _table_md(table: Table) -> str:
    rows = []
    for row in table.rows:
        cells = [" ".join(c.text.split()) for c in row.cells]
        rows.append("| " + " | ".join(cells) + " |")
    if len(rows) > 1:
        rows.insert(1, "|" + "---|" * len(table.rows[0].cells))
    return "\n".join(rows)


def extract_docx(data: bytes) -> ParsedDocument:
    document = docx.Document(io.BytesIO(data))
    blocks: list[Block] = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para = Paragraph(child, document)
            text = para.text.strip()
            if not text:
                continue
            style = (para.style.name if para.style is not None else "") or ""
            match = _HEADING.match(style)
            if style.lower() == "title":
                blocks.append(Block(BlockKind.HEADING, text, None, 1))
            elif match:
                blocks.append(Block(BlockKind.HEADING, text, None, int(match.group(2) or 1)))
            else:
                blocks.append(Block(BlockKind.PARAGRAPH, text, None))
        elif tag == "tbl":
            md = _table_md(Table(child, document))
            if md.strip():
                blocks.append(Block(BlockKind.TABLE, md, None))
    props = document.core_properties
    meta = {
        k: v for k, v in {"title": props.title, "author": props.author, "subject": props.subject}.items() if v
    }
    return ParsedDocument(blocks=blocks, pages=[], page_count=None, raw_metadata=meta)
