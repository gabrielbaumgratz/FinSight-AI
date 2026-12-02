"""Comparações determinísticas entre documentos/períodos. Nenhuma aritmética via LLM."""

from decimal import Decimal

from app.financial.normalize import pct_change
from app.models import FinancialMetric
from app.models.enums import MetricType, VerificationStatus

_STATUS_RANK = {
    VerificationStatus.USER_VERIFIED: 3,
    VerificationStatus.SOURCE_VERIFIED: 2,
    VerificationStatus.UNVERIFIED: 1,
    VerificationStatus.REJECTED: 0,
}


def pick_metric(metrics: list[FinancialMetric], fiscal_year: int | None) -> FinancialMetric | None:
    """Escolhe a melhor métrica do documento para o período do próprio documento."""
    usable = [m for m in metrics if m.verification_status != VerificationStatus.REJECTED]
    if not usable:
        return None
    same_period = [m for m in usable if fiscal_year is None or m.fiscal_year == fiscal_year]
    pool = same_period or []
    if not pool:
        return None
    return max(pool, key=lambda m: (_STATUS_RANK[m.verification_status], m.confidence))


def compare_values(a: FinancialMetric | None, b: FinancialMetric | None) -> dict:
    if a is None or b is None:
        return {"comparable": False, "reason": "missing value"}
    if (a.currency or "") != (b.currency or ""):
        return {"comparable": False, "reason": f"currency differs ({a.currency} vs {b.currency})"}
    if a.consolidation != b.consolidation and "unknown" not in (a.consolidation, b.consolidation):
        return {"comparable": False, "reason": "consolidation scope differs"}
    abs_change: Decimal = b.value - a.value
    return {
        "comparable": True,
        "abs_change": abs_change,
        "pct_change": pct_change(a.value, b.value),
        "reason": None,
    }


def ordered_metric_types(requested: list[MetricType]) -> list[MetricType]:
    return [m for m in MetricType if m in requested]
