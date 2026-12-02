"""Validação de citações e checagem numérica — feita pelo backend, não pelo LLM.

1. Extrai marcadores [S#]; remove os que não existem no mapa de fontes.
2. Para cada sentença citada, verifica se os números dela aparecem nas fontes citadas.
3. Define grounding_status.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from app.generation.context import Source
from app.models.enums import GroundingStatus

MARKER = re.compile(r"\[(S\d{1,3})\]")
_GROUP = re.compile(r"\[(S\d{1,3}(?:\s*,\s*S\d{1,3})+)\]")
_NUMBER = re.compile(r"(?<![\w.])\(?-?\$?€?£?\d[\d,]*(?:\.\d+)?%?\)?")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\[*\-•])|\n+")
_TRAILING_MARKERS = re.compile(r"([.!?])((?:\s*\[S\d{1,3}\])+)")
_SCALES = tuple(Decimal(10) ** e for e in (0, 3, -3, 6, -6, 9, -9))
INSUFFICIENT_PHRASES = (
    "do not contain sufficient evidence",
    "does not contain sufficient",
    "not contain enough",
    "no information",
    "not mentioned in the",
)


@dataclass(slots=True)
class ValidationResult:
    text: str
    cited_markers: list[str]
    invalid_markers: list[str]
    unverified_figures: list[dict] = field(default_factory=list)
    uncited_sentences: int = 0
    status: GroundingStatus = GroundingStatus.GROUNDED


def normalize_number(raw: str) -> Decimal | None:
    s = raw.strip().strip("()").replace("$", "").replace("€", "").replace("£", "")
    s = s.replace(",", "").rstrip("%")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _numbers(text: str) -> set[Decimal]:
    out = set()
    for raw in _NUMBER.findall(text):
        n = normalize_number(raw)
        if n is not None:
            out.add(abs(n))
    return out


def _is_trivial(n: Decimal) -> bool:
    # Anos e enumerações pequenas não são "valores financeiros" para a checagem.
    return (1900 <= n <= 2100 and n == n.to_integral_value()) or (n <= 10 and n == int(n))


def split_group_markers(text: str) -> str:
    """Normaliza [S1, S2] para [S1][S2]."""
    return _GROUP.sub(lambda m: "".join(f"[{x.strip()}]" for x in m.group(1).split(",")), text)


def validate_answer(answer: str, sources: dict[str, Source]) -> ValidationResult:
    text = split_group_markers(answer)
    invalid: list[str] = []

    def _strip_invalid(m: re.Match) -> str:
        if m.group(1) in sources:
            return m.group(0)
        invalid.append(m.group(1))
        return ""

    text = MARKER.sub(_strip_invalid, text)
    cited = list(dict.fromkeys(MARKER.findall(text)))

    unverified: list[dict] = []
    uncited = 0
    # "…160 million. [S1]" -> "…160 million[S1]." para o marcador ficar na frase que ele cita.
    analysed = _TRAILING_MARKERS.sub(lambda m: m.group(2).replace(" ", "") + m.group(1), text)
    for sentence in _SENTENCE.split(analysed):
        sentence = sentence.strip()
        if len(sentence) < 25 or sentence.lower().startswith("interpretation"):
            continue
        markers = MARKER.findall(sentence)
        figures = {n for n in _numbers(MARKER.sub("", sentence)) if not _is_trivial(n)}
        if not markers:
            if figures:
                uncited += 1
            continue
        source_numbers: set[Decimal] = set()
        for marker in markers:
            source_numbers |= _numbers(sources[marker].text)
        for fig in figures:
            # Aceita mudança de escala (ex.: "4.2 billion" vs "4,200" em milhões).
            if not any(fig * s in source_numbers for s in _SCALES):
                unverified.append({"figure": str(fig), "sentence": sentence[:300], "markers": markers})

    lower = text.lower()
    if any(p in lower for p in INSUFFICIENT_PHRASES) and not cited:
        status = GroundingStatus.INSUFFICIENT_EVIDENCE
    elif not cited:
        status = GroundingStatus.FAILED_VALIDATION
    elif unverified or invalid or uncited:
        status = GroundingStatus.PARTIALLY_GROUNDED
    else:
        status = GroundingStatus.GROUNDED
    return ValidationResult(
        text=text,
        cited_markers=cited,
        invalid_markers=invalid,
        unverified_figures=unverified,
        uncited_sentences=uncited,
        status=status,
    )
