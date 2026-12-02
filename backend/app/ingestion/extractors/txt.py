"""Extração de TXT: detecção de encoding e headings por convenções de texto puro."""

import re

from charset_normalizer import from_bytes

from app.ingestion.types import Block, BlockKind, ParsedDocument

_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
_NUMBERED = re.compile(r"^(\d+(\.\d+)*)\.?\s+[A-Z][^.]{2,80}$")


def decode_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        best = from_bytes(data).best()
        return str(best) if best else data.decode("latin-1")


def extract_txt(data: bytes) -> ParsedDocument:
    text = decode_text(data).replace("\r\n", "\n")
    blocks: list[Block] = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        lines = para.split("\n")
        first = lines[0].strip()
        md = _MD_HEADING.match(first)
        is_caps = first.isupper() and 3 < len(first) <= 80 and any(c.isalpha() for c in first)
        if md or is_caps or _NUMBERED.match(first):
            level = len(md.group(1)) if md else 2
            blocks.append(Block(BlockKind.HEADING, md.group(2) if md else first, None, level))
            rest = "\n".join(lines[1:]).strip()
            if rest:
                blocks.append(_classify(rest))
        else:
            blocks.append(_classify(para))
    return ParsedDocument(blocks=blocks, pages=[], page_count=None)


def _classify(text: str) -> Block:
    lines = text.split("\n")
    if len(lines) >= 2 and all(line.strip().startswith("|") for line in lines):
        return Block(BlockKind.TABLE, text, None)
    return Block(BlockKind.PARAGRAPH, text, None)
