"""Métricas extraídas, verificação humana e comparações determinísticas."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query, Request
from sqlalchemy import select

from app.api.deps import DbSession, Org, require_role
from app.chunking.context import period_label
from app.core.errors import NotFoundError
from app.financial.compare import compare_values, ordered_metric_types, pick_metric
from app.models import Document, FinancialMetric
from app.models.enums import MetricType, Role, VerificationStatus
from app.schemas.research import (
    ComparisonCell,
    ComparisonColumn,
    ComparisonRequest,
    ComparisonResponse,
    ComparisonRow,
    MetricOut,
    MetricUpdate,
)
from app.services.audit import audit

router = APIRouter(tags=["financial"])


@router.get("/metrics", response_model=list[MetricOut])
async def list_metrics(
    ctx: Org,
    db: DbSession,
    document_id: uuid.UUID | None = None,
    company_id: uuid.UUID | None = None,
    metric_type: MetricType | None = None,
    fiscal_year: int | None = None,
    verification_status: VerificationStatus | None = None,
    limit: int = Query(default=200, le=500),
):
    stmt = (
        select(FinancialMetric)
        .join(Document, Document.id == FinancialMetric.document_id)
        .where(
            FinancialMetric.organization_id == ctx.organization_id,
            Document.deleted_at.is_(None),
            FinancialMetric.version_id == Document.current_version_id,
        )
    )
    for column, value in (
        (FinancialMetric.document_id, document_id),
        (FinancialMetric.company_id, company_id),
        (FinancialMetric.metric_type, metric_type),
        (FinancialMetric.fiscal_year, fiscal_year),
        (FinancialMetric.verification_status, verification_status),
    ):
        if value is not None:
            stmt = stmt.where(column == value)
    rows = await db.scalars(
        stmt.order_by(FinancialMetric.metric_type, FinancialMetric.fiscal_year.desc()).limit(limit)
    )
    return list(rows)


@router.patch("/metrics/{metric_id}", response_model=MetricOut)
async def verify_metric(
    metric_id: uuid.UUID,
    body: MetricUpdate,
    request: Request,
    db: DbSession,
    ctx: Annotated[Org, require_role(Role.ANALYST)],
):
    metric = await db.scalar(
        select(FinancialMetric).where(
            FinancialMetric.id == metric_id, FinancialMetric.organization_id == ctx.organization_id
        )
    )
    if metric is None:
        raise NotFoundError("Metric not found")
    metric.verification_status = body.verification_status
    metric.verification_note = body.note
    metric.verified_by, metric.verified_at = ctx.user.id, datetime.now(UTC)
    audit(
        db,
        "metric.verify",
        request=request,
        organization_id=ctx.organization_id,
        user_id=ctx.user.id,
        resource_type="metric",
        resource_id=metric.id,
        status=body.verification_status.value,
    )
    await db.commit()
    await db.refresh(metric)
    return metric


@router.post("/comparisons", response_model=ComparisonResponse)
async def compare(body: ComparisonRequest, ctx: Org, db: DbSession):
    docs = list(
        (
            await db.scalars(
                select(Document).where(
                    Document.id.in_(body.document_ids),
                    Document.organization_id == ctx.organization_id,
                    Document.deleted_at.is_(None),
                )
            )
        ).unique()
    )
    if len(docs) != len(set(body.document_ids)):
        raise NotFoundError("One or more documents were not found")
    docs.sort(key=lambda d: (d.fiscal_year or 0, d.fiscal_period or "", d.title))
    metrics = list(
        await db.scalars(
            select(FinancialMetric).where(
                FinancialMetric.document_id.in_([d.id for d in docs]),
                FinancialMetric.organization_id == ctx.organization_id,
                FinancialMetric.metric_type.in_(body.metric_types),
            )
        )
    )
    if not body.include_unverified:
        metrics = [
            m
            for m in metrics
            if m.verification_status in (VerificationStatus.SOURCE_VERIFIED, VerificationStatus.USER_VERIFIED)
        ]

    columns = [
        ComparisonColumn(
            document_id=d.id,
            title=d.title,
            company=d.company.name if d.company else None,
            period=period_label(d.fiscal_year, d.fiscal_period.value if d.fiscal_period else None),
            fiscal_year=d.fiscal_year,
        )
        for d in docs
    ]
    rows: list[ComparisonRow] = []
    notes: list[str] = []
    marker_n = 0
    for metric_type in ordered_metric_types(body.metric_types):
        picked = []
        for d in docs:
            pool = [
                m
                for m in metrics
                if m.document_id == d.id
                and m.metric_type == metric_type
                and m.version_id == d.current_version_id
            ]
            picked.append(pick_metric(pool, d.fiscal_year))
        if not any(picked):
            continue
        cells = []
        for d, m in zip(docs, picked, strict=True):
            marker = None
            if m:
                marker_n += 1
                marker = f"M{marker_n}"
            cells.append(
                ComparisonCell(
                    document_id=d.id,
                    metric_id=m.id if m else None,
                    value=m.value if m else None,
                    currency=m.currency if m else None,
                    verification_status=m.verification_status if m else None,
                    page_number=m.page_number if m else None,
                    confidence=m.confidence if m else None,
                    marker=marker,
                )
            )
        changes = []
        for i in range(1, len(docs)):
            change = compare_values(picked[i - 1], picked[i])
            changes.append({"from": str(docs[i - 1].id), "to": str(docs[i].id), **change})
        rows.append(ComparisonRow(metric_type=metric_type, cells=cells, changes=changes))
    if any(c.verification_status == VerificationStatus.UNVERIFIED for r in rows for c in r.cells):
        notes.append("Some values are unverified extractions; check the source page before use.")
    if len({c.company for c in columns}) > 1:
        notes.append("Documents belong to different companies; compare definitions carefully.")
    if not rows:
        notes.append("No comparable financial metrics were extracted from these documents.")
    return ComparisonResponse(columns=columns, rows=rows, notes=notes)
