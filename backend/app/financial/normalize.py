"""Normalização determinística de valores financeiros com Decimal (ADR-0007)."""

import re
from decimal import Decimal, InvalidOperation

from app.models.enums import Scale

SCALE_FACTORS = {
    Scale.UNITS: Decimal(1),
    Scale.THOUSANDS: Decimal(10) ** 3,
    Scale.MILLIONS: Decimal(10) ** 6,
    Scale.BILLIONS: Decimal(10) ** 9,
}
_SCALE_PATTERNS = [
    (Scale.BILLIONS, r"\b(in |\()?(billions?|bn)\b"),
    (Scale.MILLIONS, r"\b(in |\()?(millions?|mm|mn)\b|\$\s?m\b|in \w{3} m\b"),
    (Scale.THOUSANDS, r"\b(in |\()?(thousands?|000s|'000)\b|\$\s?k\b"),
]
_CURRENCY = [
    ("USD", r"US\$|\bUSD\b|\$"),
    ("EUR", r"€|\bEUR\b"),
    ("GBP", r"£|\bGBP\b"),
    ("BRL", r"R\$|\bBRL\b"),
    ("JPY", r"¥|\bJPY\b"),
    ("CHF", r"\bCHF\b"),
]
_VALUE = re.compile(r"^\(?-?\s?[$€£¥]?\s?\d[\d,]*(\.\d+)?\)?%?$")


def detect_scale(text: str) -> Scale | None:
    lower = text.lower()
    for scale, pattern in _SCALE_PATTERNS:
        if re.search(pattern, lower):
            return scale
    return None


def detect_currency(text: str) -> str | None:
    for code, pattern in _CURRENCY:
        if re.search(pattern, text):
            return code
    return None


def parse_value(raw: str) -> Decimal | None:
    """'(1,234.5)' -> -1234.5 ; '1,234' -> 1234 ; '—' -> None."""
    s = raw.strip().replace("−", "-").replace(" ", "")
    if not s or not _VALUE.match(s) or s.endswith("%"):
        return None
    negative = (s.startswith("(") and s.endswith(")")) or s.startswith("-")
    digits = re.sub(r"[^\d.]", "", s)
    try:
        value = Decimal(digits)
    except InvalidOperation:
        return None
    return -value if negative else value


def to_base_units(value: Decimal, scale: Scale) -> Decimal:
    return value * SCALE_FACTORS[scale]


def pct_change(old: Decimal, new: Decimal) -> Decimal | None:
    if old == 0:
        return None
    return ((new - old) / abs(old) * 100).quantize(Decimal("0.01"))
