"""Extração de métricas financeiras de tabelas Markdown e linhas rotuladas.

Cada métrica sai com valor bruto, valor normalizado, escala, moeda, período, página,
chunk de origem, método e confiança. Status inicial: unverified; vira source_verified
somente se o valor bruto aparece literalmente no texto do chunk de origem.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.financial.normalize import detect_currency, detect_scale, parse_value
from app.models.enums import Consolidation, ExtractionMethod, MetricType, Scale

LABELS: list[tuple[MetricType, re.Pattern]] = [
    (
        MetricType.REVENUE,
        re.compile(
            r"^(total )?(net )?(revenues?|sales|turnover)( total)?$|"
            r"^total net sales$",
            re.I,
        ),
    ),
    (MetricType.GROSS_PROFIT, re.compile(r"^gross (profit|margin)$", re.I)),
    (MetricType.OPERATING_EXPENSES, re.compile(r"^(total )?operating (expenses|costs)$", re.I)),
    (
        MetricType.OPERATING_INCOME,
        re.compile(
            r"^(operating (income|profit)|income from "
            r"operations)( \(loss\))?$",
            re.I,
        ),
    ),
    (MetricType.EBITDA, re.compile(r"^(adjusted )?ebitda$", re.I)),
    (
        MetricType.NET_INCOME,
        re.compile(
            r"^net (income|profit|earnings)( \(loss\))?"
            r"( attributable to [\w\s.,&]+)?$",
            re.I,
        ),
    ),
    (MetricType.TOTAL_ASSETS, re.compile(r"^total assets$", re.I)),
    (MetricType.TOTAL_LIABILITIES, re.compile(r"^total liabilities$", re.I)),
    (MetricType.TOTAL_DEBT, re.compile(r"^(total )?(debt|borrowings)|^total (long-term )?debt$", re.I)),
    (
        MetricType.OPERATING_CASH_FLOW,
        re.compile(
            r"^(net )?cash (provided by|from|generated "
            r"(by|from)) operating activities$",
            re.I,
        ),
    ),
]
_YEAR = re.compile(r"\b(?:FY\s?)?((?:19|20)\d{2})\b")
_QUARTER = re.compile(r"\bQ([1-4])\b", re.I)


@dataclass(slots=True)
class MetricCandidate:
    metric_type: MetricType
    label_raw: str
    value_raw: str
    value: Decimal
    scale: Scale
    currency: str | None
    period_label: str | None
    fiscal_year: int | None
    fiscal_period: str | None
    consolidation: Consolidation
    method: ExtractionMethod
    confidence: float
    verified: bool


def classify_label(label: str) -> MetricType | None:
    clean = re.sub(r"[\s:*]+", " ", re.sub(r"\(\d\)|\[\d\]", "", label)).strip(" .-")
    for metric, pattern in LABELS:
        if pattern.match(clean):
            return metric
    return None


def _consolidation(context: str) -> Consolidation:
    lower = context.lower()
    if (
        "non-consolidated" in lower
        or "parent company only" in lower
        or "separate financial" in lower
        or "individual" in lower
    ):
        return Consolidation.NON_CONSOLIDATED
    if "consolidated" in lower:
        return Consolidation.CONSOLIDATED
    return Consolidation.UNKNOWN


def _period_from_header(header: str, default_year: int | None) -> tuple[str | None, int | None, str | None]:
    year = _YEAR.search(header)
    quarter = _QUARTER.search(header)
    y = int(year.group(1)) if year else None
    if quarter and y:
        return f"Q{quarter.group(1)} {y}", y, f"Q{quarter.group(1)}"
    if y:
        return f"FY{y}", y, "FY"
    return None, default_year, None


def extract_from_table(
    markdown: str, context: str, doc_currency: str | None, doc_year: int | None, doc_period: str | None
) -> list[MetricCandidate]:
    rows = [
        [c.strip() for c in line.strip().strip("|").split("|")]
        for line in markdown.split("\n")
        if line.strip().startswith("|")
    ]
    rows = [r for r in rows if not all(set(c) <= set("-: ") for c in r)]
    if len(rows) < 2:
        return []
    header = rows[0]
    scale_context = f"{context}\n{' '.join(header)}"
    scale = detect_scale(scale_context)
    currency = detect_currency(scale_context) or doc_currency
    consolidation = _consolidation(context)
    out: list[MetricCandidate] = []
    for row in rows[1:]:
        if not row:
            continue
        metric = classify_label(row[0])
        if metric is None:
            continue
        for col, cell in enumerate(row[1:], start=1):
            value = parse_value(cell)
            if value is None:
                continue
            col_header = header[col] if col < len(header) else ""
            period_label, year, period = _period_from_header(col_header, None)
            if year is None and col == 1:
                year, period = doc_year, doc_period
                period_label = (
                    f"{period} {year}" if period and period != "FY" else (f"FY{year}" if year else None)
                )
            confidence = (
                0.5 + 0.2 * (scale is not None) + 0.2 * (year is not None) + 0.1 * (currency is not None)
            )
            out.append(
                MetricCandidate(
                    metric_type=metric,
                    label_raw=row[0][:300],
                    value_raw=cell[:64],
                    value=value,
                    scale=scale or Scale.UNITS,
                    currency=currency,
                    period_label=period_label,
                    fiscal_year=year,
                    fiscal_period=period,
                    consolidation=consolidation,
                    method=ExtractionMethod.TABLE,
                    confidence=round(min(confidence, 0.95), 2),
                    verified=cell in markdown,
                )
            )
    return out


_LINE = re.compile(
    r"(?P<label>(?:total |net |adjusted )?(?:revenues?|net sales|sales|operating income|"
    r"operating profit|net income|net profit|ebitda|total assets|total liabilities|total debt|"
    r"operating expenses|gross profit))\s+(?:was|were|of|totaled|totalled|amounted to|reached)"
    r"\s+(?P<cur>US\$|\$|€|£|R\$|USD |EUR |GBP )?(?P<num>\d[\d,]*(?:\.\d+)?)\s*"
    r"(?P<scale>billion|million|thousand|bn|m)?\b",
    re.I,
)


def extract_from_text(
    text: str, doc_currency: str | None, doc_year: int | None, doc_period: str | None
) -> list[MetricCandidate]:
    out = []
    for m in _LINE.finditer(text):
        metric = classify_label(m.group("label"))
        value = parse_value(m.group("num"))
        if metric is None or value is None:
            continue
        scale_word = (m.group("scale") or "").lower()
        scale = {
            "billion": Scale.BILLIONS,
            "bn": Scale.BILLIONS,
            "million": Scale.MILLIONS,
            "m": Scale.MILLIONS,
            "thousand": Scale.THOUSANDS,
        }.get(scale_word, Scale.UNITS)
        window = text[max(m.start() - 80, 0) : m.end() + 80]
        year = _YEAR.search(window)
        y = int(year.group(1)) if year else doc_year
        currency = detect_currency(m.group("cur") or "") or doc_currency
        out.append(
            MetricCandidate(
                metric_type=metric,
                label_raw=m.group("label"),
                value_raw=m.group(0)[:64],
                value=value,
                scale=scale,
                currency=currency,
                period_label=f"FY{y}" if y else None,
                fiscal_year=y,
                fiscal_period=doc_period if y == doc_year else "FY",
                consolidation=_consolidation(window),
                method=ExtractionMethod.PATTERN,
                confidence=round(0.4 + 0.2 * bool(m.group("scale")) + 0.1 * bool(year), 2),
                verified=m.group(0) in text,
            )
        )
    return out
