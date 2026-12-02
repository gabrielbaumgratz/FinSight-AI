"""Processamento de consulta: reescrita, expansão financeira e filtros de período.

Tudo aqui é determinístico; condensação com histórico e multi-query via LLM ficam em
app.rag.query_llm para que este módulo seja testável sem provedor.
"""

import re
from dataclasses import dataclass, field

from app.models.enums import FiscalPeriod

STOPWORDS = set(
    """a an and are as at be been but by can could did do does for from had has have
how i if in into is it its may me might more most my no not of on or our should so than that the
their them then there these they this those to was we were what when where which while who why
will with would you your about any all also between both each just only other over same such
very company companys companies tell show give find please list document documents report
reports mention mentions""".split()
)

# Sinônimos financeiros: usados na expansão da busca textual (não alteram a pergunta ao LLM).
SYNONYMS: dict[str, list[str]] = {
    "revenue": ["revenues", "sales", "turnover", "net sales"],
    "sales": ["revenue", "net sales"],
    "turnover": ["revenue", "sales"],
    "profit": ["income", "earnings"],
    "earnings": ["income", "profit"],
    "net income": ["net profit", "net earnings"],
    "operating income": ["operating profit", "ebit"],
    "ebitda": ["adjusted ebitda"],
    "opex": ["operating expenses"],
    "operating expenses": ["opex", "operating costs", "sg&a"],
    "debt": ["borrowings", "loans", "notes payable", "indebtedness"],
    "leverage": ["debt", "net debt"],
    "cash flow": ["cash flows", "operating activities"],
    "margin": ["margins", "profitability"],
    "risk": ["risks", "risk factors", "uncertainties"],
    "guidance": ["outlook", "forecast"],
    "decline": ["decrease", "decreased", "fell", "lower"],
    "growth": ["increase", "increased", "grew"],
    "assets": ["total assets"],
    "liabilities": ["total liabilities"],
}

_YEAR = re.compile(r"\b(?:fy\s?)?((?:19|20)\d{2})\b", re.I)
_QUARTER = re.compile(r"\b(q[1-4])\b|\b(first|second|third|fourth) quarter\b", re.I)
_HALF = re.compile(r"\b(h[12])\b|\b(first|second) half\b", re.I)
_ORD = {"first": "1", "second": "2", "third": "3", "fourth": "4"}
_TERM = re.compile(r"[a-z0-9]+(?:&[a-z0-9]+)?")


@dataclass(slots=True)
class ProcessedQuery:
    original: str
    standalone: str
    search_text: str
    keywords: list[str]
    expansions: list[str] = field(default_factory=list)
    fiscal_years: list[int] = field(default_factory=list)
    fiscal_periods: list[str] = field(default_factory=list)
    variants: list[str] = field(default_factory=list)

    def trace(self) -> dict:
        return {
            "standalone": self.standalone,
            "keywords": self.keywords,
            "expansions": self.expansions,
            "fiscal_years": self.fiscal_years,
            "fiscal_periods": self.fiscal_periods,
            "variants": self.variants,
        }


def parse_periods(text: str) -> tuple[list[int], list[str]]:
    years = sorted({int(y) for y in _YEAR.findall(text)})
    periods: set[str] = set()
    for m in _QUARTER.finditer(text):
        periods.add((m.group(1) or f"Q{_ORD[m.group(2).lower()]}").upper())
    for m in _HALF.finditer(text):
        periods.add((m.group(1) or f"H{_ORD[m.group(2).lower()]}").upper())
    if re.search(r"\b(annual|full[- ]year|fiscal year|fy)\b", text, re.I) and not periods:
        periods.add(FiscalPeriod.FY.value)
    return years, sorted(periods)


def keywords(text: str) -> list[str]:
    seen: list[str] = []
    for term in _TERM.findall(text.lower()):
        if term not in STOPWORDS and len(term) > 1 and term not in seen:
            seen.append(term)
    return seen


def rewrite(text: str) -> str:
    """Normalizações leves: abreviações financeiras e espaços."""
    out = re.sub(r"\bopex\b", "operating expenses", text, flags=re.I)
    out = re.sub(r"\bcapex\b", "capital expenditures", out, flags=re.I)
    out = re.sub(r"\byoy\b", "year over year", out, flags=re.I)
    out = re.sub(r"\bq/q\b|\bqoq\b", "quarter over quarter", out, flags=re.I)
    return " ".join(out.split())


def expand(text: str) -> list[str]:
    lower = text.lower()
    extra: list[str] = []
    for term, syns in SYNONYMS.items():
        if re.search(rf"\b{re.escape(term)}\b", lower):
            extra.extend(s for s in syns if s not in lower and s not in extra)
    return extra


def process_query(
    question: str, standalone: str | None = None, *, rewriting: bool = True, expansion: bool = True
) -> ProcessedQuery:
    base = standalone or question
    search_text = rewrite(base) if rewriting else base
    expansions = expand(search_text) if expansion else []
    # O período que o usuário escreveu agora vence o da pergunta reescrita com o histórico.
    years, periods = parse_periods(question)
    if not years:
        years, periods = parse_periods(base)
    return ProcessedQuery(
        original=question,
        standalone=base,
        search_text=search_text,
        keywords=keywords(search_text),
        expansions=expansions,
        fiscal_years=years,
        fiscal_periods=periods,
    )


def to_tsquery(terms: list[str]) -> str | None:
    """Monta tsquery OR segura: só [a-z0-9], cada frase vira 'a <-> b'."""
    parts: list[str] = []
    for term in terms:
        words = _TERM.findall(term.lower().replace("&", " "))
        words = [w for w in words if w not in STOPWORDS or len(words) > 1]
        if not words:
            continue
        parts.append(" <-> ".join(words) if len(words) > 1 else words[0])
    unique = list(dict.fromkeys(parts))
    return " | ".join(f"({p})" if "<->" in p else p for p in unique) or None
