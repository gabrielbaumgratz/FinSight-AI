"""Contextual retrieval determinístico: cabeçalho com empresa, documento, período e seção."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentContext:
    title: str
    company: str | None
    document_type: str | None
    period: str | None


def period_label(fiscal_year: int | None, fiscal_period: str | None) -> str | None:
    if not fiscal_year:
        return None
    if not fiscal_period or fiscal_period == "FY":
        return f"FY{fiscal_year}"
    return f"{fiscal_period} {fiscal_year}"


def context_header(ctx: DocumentContext, section_path: list[str], page: int | None) -> str:
    parts = [
        p
        for p in (
            ctx.company,
            ctx.title,
            ctx.document_type and ctx.document_type.replace("_", " ").title(),
            ctx.period,
        )
        if p
    ]
    if section_path:
        parts.append("Section: " + " > ".join(section_path[-3:]))
    if page is not None:
        parts.append(f"p. {page}")
    return "[" + " · ".join(parts) + "]"


def contextualize(content: str, ctx: DocumentContext, section_path: list[str], page: int | None) -> str:
    return f"{context_header(ctx, section_path, page)}\n{content}"
