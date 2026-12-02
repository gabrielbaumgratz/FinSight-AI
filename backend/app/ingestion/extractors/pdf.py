"""Extração de PDF com PyMuPDF: texto por bloco, headings por tipografia, tabelas e OCR."""

from collections import Counter
from statistics import median

import pymupdf

from app.ingestion.types import Block, BlockKind, PageText, ParsedDocument

OCR_MIN_CHARS = 50


class PDFExtractionError(Exception):
    pass


def _span_stats(page_dict: dict) -> list[tuple[str, float, bool, tuple]]:
    """Retorna (texto, tamanho de fonte dominante, negrito, bbox) por bloco de texto."""
    out = []
    for block in page_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        lines, sizes, bold_chars, total_chars = [], [], 0, 0
        for line in block.get("lines", []):
            parts = []
            for span in line.get("spans", []):
                t = span.get("text", "")
                parts.append(t)
                n = len(t.strip())
                sizes.extend([round(span.get("size", 0), 1)] * max(n, 1))
                total_chars += n
                if span.get("flags", 0) & 16 or "bold" in span.get("font", "").lower():
                    bold_chars += n
            lines.append("".join(parts))
        text = "\n".join(lines).strip()
        if text:
            size = Counter(sizes).most_common(1)[0][0] if sizes else 0.0
            out.append((text, size, total_chars > 0 and bold_chars / total_chars > 0.6, tuple(block["bbox"])))
    return out


def _inside(bbox: tuple, rects: list) -> bool:
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return any(r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1 for r in rects)


def _caption_above(stats: list, rect) -> str | None:
    """Texto curto logo acima da tabela (ex.: 'Income Statement (in USD millions)')."""
    best, best_gap = None, 40.0
    for text, _, _, bbox in stats:
        gap = rect.y0 - bbox[3]
        if 0 <= gap < best_gap and len(text) <= 160 and bbox[0] < rect.x1 and bbox[2] > rect.x0:
            best, best_gap = " ".join(text.split()), gap
    return best


def _table_markdown(table) -> str | None:
    try:
        md = table.to_markdown(clean=False)
    except Exception:
        rows = table.extract()
        if not rows:
            return None
        md = "\n".join("| " + " | ".join((c or "").strip() for c in r) + " |" for r in rows)
    md = md.strip()
    return md if md.count("|") >= 4 else None


def extract_pdf(data: bytes, max_pages: int, ocr_language: str = "eng") -> ParsedDocument:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise PDFExtractionError("Could not open PDF") from exc
    if doc.needs_pass:
        raise PDFExtractionError("Encrypted PDFs are not supported")
    if doc.page_count > max_pages:
        raise PDFExtractionError(f"PDF has {doc.page_count} pages; limit is {max_pages}")

    warnings: list[str] = []
    raw_pages: list[tuple[int, list, list[str], str | None, bool]] = []
    all_sizes: list[float] = []

    for index, page in enumerate(doc):
        number = index + 1
        label = page.get_label() or None
        ocr_used = False
        page_dict = page.get_text("dict", sort=True)
        stats = _span_stats(page_dict)
        if sum(len(s[0]) for s in stats) < OCR_MIN_CHARS and page.get_images():
            try:
                tp = page.get_textpage_ocr(language=ocr_language, dpi=200, full=True)
                stats = _span_stats(page.get_text("dict", textpage=tp, sort=True))
                ocr_used = True
            except Exception:
                warnings.append(f"page {number}: OCR unavailable (install Tesseract)")
        tables_md: list[str] = []
        table_rects = []
        captions: set[str] = set()
        try:
            for table in page.find_tables().tables:
                md = _table_markdown(table)
                if md:
                    rect = pymupdf.Rect(table.bbox)
                    caption = _caption_above(stats, rect)
                    if caption:
                        captions.add(caption)
                    tables_md.append(f"{caption}\n{md}" if caption else md)
                    table_rects.append(rect)
        except Exception:
            warnings.append(f"page {number}: table detection failed")
        stats = [
            s for s in stats if not _inside(s[3], table_rects) and " ".join(s[0].split()) not in captions
        ]
        all_sizes.extend(s[1] for s in stats for _ in range(max(len(s[0]) // 40, 1)))
        raw_pages.append((number, stats, tables_md, label, ocr_used))

    body_size = median(all_sizes) if all_sizes else 10.0
    blocks: list[Block] = []
    pages: list[PageText] = []
    for number, stats, tables_md, label, ocr_used in raw_pages:
        page_parts = []
        for text, size, bold, _ in stats:
            one_line = " ".join(text.split())
            is_heading = (
                len(one_line) <= 120
                and not one_line.endswith((".", ",", ";"))
                and (size >= body_size * 1.18 or (bold and size >= body_size * 0.98))
                and any(c.isalpha() for c in one_line)
            )
            if is_heading:
                level = 1 if size >= body_size * 1.5 else 2 if size >= body_size * 1.18 else 3
                blocks.append(Block(BlockKind.HEADING, one_line, number, level))
            else:
                blocks.append(Block(BlockKind.PARAGRAPH, text, number))
            page_parts.append(text)
        for md in tables_md:
            blocks.append(Block(BlockKind.TABLE, md, number))
            page_parts.append(md)
        pages.append(PageText(number, "\n\n".join(page_parts), label, ocr_used))

    meta = {k: v for k, v in (doc.metadata or {}).items() if v}
    doc.close()
    return ParsedDocument(
        blocks=blocks, pages=pages, page_count=len(pages), raw_metadata=meta, warnings=warnings
    )
