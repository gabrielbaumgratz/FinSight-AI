"""Métricas de recuperação e de geração (determinísticas, reproduzíveis em CI).

Relevância é definida por evidência: um chunk é relevante para uma pergunta se pertence a
um dos documentos esperados e contém algum dos trechos de evidência esperados. Isso torna
as métricas estáveis quando a estratégia de chunking muda.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvidenceUnit:
    file: str
    text: str


def is_relevant(file: str, content: str, units: list[EvidenceUnit]) -> bool:
    lower = content.lower()
    return any(u.file == file and u.text.lower() in lower for u in units)


def covered_units(retrieved: list[tuple[str, str]], units: list[EvidenceUnit]) -> set[int]:
    out = set()
    for i, u in enumerate(units):
        if any(f == u.file and u.text.lower() in c.lower() for f, c in retrieved):
            out.add(i)
    return out


def recall_at_k(retrieved: list[tuple[str, str]], units: list[EvidenceUnit], k: int) -> float:
    """Fração das unidades de evidência cobertas pelos top-k chunks."""
    if not units:
        return 0.0
    return len(covered_units(retrieved[:k], units)) / len(units)


def precision_at_k(relevance: list[bool], k: int) -> float:
    top = relevance[:k]
    return sum(top) / k if k else 0.0


def reciprocal_rank(relevance: list[bool]) -> float:
    for i, rel in enumerate(relevance, start=1):
        if rel:
            return 1.0 / i
    return 0.0


def ndcg_at_k(relevance: list[bool], k: int, n_relevant: int) -> float:
    """nDCG binário; o ideal assume n_relevant itens relevantes no topo.

    n_relevant deve ser >= número de relevantes recuperados, senão o valor passa de 1.
    """
    dcg = sum(1.0 / math.log2(i + 1) for i, rel in enumerate(relevance[:k], start=1) if rel)
    ideal_hits = min(max(n_relevant, 1), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return dcg / idcg if idcg else 0.0


def term_coverage(answer: str, terms: list[str]) -> float:
    if not terms:
        return 1.0
    lower = answer.lower()
    return sum(1 for t in terms if t.lower() in lower) / len(terms)


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0
