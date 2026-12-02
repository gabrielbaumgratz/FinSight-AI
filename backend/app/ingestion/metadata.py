"""Inferência determinística de metadados (empresa, tipo, período, moeda).

Metadados informados pelo usuário no upload sempre têm prioridade sobre os inferidos.
"""

import re
from collections import Counter
from dataclasses import asdict, dataclass

from app.models.enums import DocumentType, FiscalPeriod

_TYPE_PATTERNS = [
    (DocumentType.ANNUAL_REPORT, r"\bannual report\b|\bform 10-k\b|\b10-k\b|relat[óo]rio anual"),
    (
        DocumentType.QUARTERLY_REPORT,
        r"\bquarterly report\b|\bform 10-q\b|\b10-q\b|\bq[1-4]\s+(?:19|20)\d{2}\b|"
        r"\bquarter ended\b|relat[óo]rio trimestral|\binterim report\b",
    ),
    (DocumentType.EARNINGS_PRESENTATION, r"earnings (call|presentation|release)|investor presentation"),
    (
        DocumentType.FINANCIAL_STATEMENT,
        r"(consolidated )?financial statements|balance sheet|statement of cash flows",
    ),
    (DocumentType.MANAGEMENT_REPORT, r"management (report|discussion)|md&a"),
    (DocumentType.DISCLOSURE, r"\b8-k\b|material fact|fato relevante|press release"),
    (DocumentType.RESEARCH, r"equity research|price target|analyst report"),
]
_CURRENCIES = {"US$": "USD", "$": "USD", "€": "EUR", "£": "GBP", "R$": "BRL", "¥": "JPY"}
_ISO = re.compile(r"\b(USD|EUR|GBP|BRL|JPY|CHF|CAD|AUD|CNY)\b")
_COMPANY = re.compile(
    r"\b([A-Z][A-Za-z0-9&.\-]+(?:\s+[A-Z][A-Za-z0-9&.\-]+){0,4}\s+"
    r"(?:Inc\.?|Corp(?:oration)?\.?|Ltd\.?|PLC|plc|S\.A\.|AG|SE|N\.V\.|Holdings|Group|Company))"
)
_QUARTER = re.compile(
    r"\b(?:Q([1-4])|(first|second|third|fourth) quarter)\b[^\n]{0,30}?((?:19|20)\d{2})", re.I
)
_FY = re.compile(r"\b(?:fiscal(?: year)?|FY|year ended[^\n]{0,20}?)\s*((?:19|20)\d{2})\b", re.I)
_ORDINAL = {"first": "1", "second": "2", "third": "3", "fourth": "4"}


@dataclass(slots=True)
class InferredMetadata:
    company_name: str | None = None
    document_type: DocumentType | None = None
    fiscal_year: int | None = None
    fiscal_period: FiscalPeriod | None = None
    currency: str | None = None

    def as_dict(self) -> dict:
        return {k: (v.value if hasattr(v, "value") else v) for k, v in asdict(self).items()}


def infer_metadata(text: str, filename: str = "", title_hint: str | None = None) -> InferredMetadata:
    head = text[:15000]
    # Título e nome do arquivo identificam o documento melhor que o corpo, que cita outros
    # períodos ("renewal in the first quarter of 2024" num relatório anual de 2023).
    label = f"{title_hint or ''}\n{re.sub(r'[_\-.]+', ' ', filename)}"
    haystack = f"{label}\n{head}"
    meta = InferredMetadata()

    for source in (label.lower(), haystack.lower()):
        for doc_type, pattern in _TYPE_PATTERNS:
            if re.search(pattern, source):
                meta.document_type = doc_type
                break
        if meta.document_type:
            break

    quarter = _QUARTER.search(label) or _QUARTER.search(head[:1500])
    if quarter and meta.document_type != DocumentType.ANNUAL_REPORT:
        q = quarter.group(1) or _ORDINAL[quarter.group(2).lower()]
        meta.fiscal_period = FiscalPeriod(f"Q{q}")
        meta.fiscal_year = int(quarter.group(3))
    else:
        label_year = re.search(r"\b((?:19|20)\d{2})\b", label)
        fy = label_year or _FY.search(haystack)
        years = [int(y) for y in re.findall(r"\b((?:19|20)\d{2})\b", head)]
        if fy:
            meta.fiscal_year = int(fy.group(1))
        elif years:
            meta.fiscal_year = Counter(years).most_common(1)[0][0]
        if meta.fiscal_year and meta.document_type in (DocumentType.ANNUAL_REPORT, None):
            meta.fiscal_period = FiscalPeriod.FY

    iso = Counter(_ISO.findall(head))
    if iso:
        meta.currency = iso.most_common(1)[0][0]
    else:
        for symbol in ("US$", "R$", "€", "£", "¥", "$"):
            if symbol in head:
                meta.currency = _CURRENCIES[symbol]
                break

    # Emissor: primeiro o título do arquivo/metadados; depois a primeira menção (capa/abertura).
    # Contagem simples erraria quando um cliente ou concorrente é muito citado.
    title_match = _COMPANY.search(title_hint or "")
    first = _COMPANY.search(head)
    if title_match:
        meta.company_name = title_match.group(1).strip()
    elif first:
        meta.company_name = first.group(1).strip()
    return meta
