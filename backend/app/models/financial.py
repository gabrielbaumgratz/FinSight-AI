"""Métricas financeiras extraídas, sempre com fonte, período e confiança."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPk, str_enum
from app.models.enums import (
    Consolidation,
    ExtractionMethod,
    FiscalPeriod,
    MetricType,
    Scale,
    VerificationStatus,
)


class FinancialMetric(UUIDPk, Timestamps, Base):
    __tablename__ = "financial_metrics"
    __table_args__ = (
        Index("ix_financial_metrics_lookup", "organization_id", "company_id", "metric_type", "fiscal_year"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), index=True
    )
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("document_chunks.id", ondelete="SET NULL"))
    company_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"))
    metric_type: Mapped[MetricType] = mapped_column(str_enum(MetricType, "metric_type"))
    label_raw: Mapped[str] = mapped_column(String(300))
    value_raw: Mapped[str] = mapped_column(String(64))
    value: Mapped[Decimal] = mapped_column(Numeric(28, 6))
    currency: Mapped[str | None] = mapped_column(String(3))
    scale: Mapped[Scale] = mapped_column(str_enum(Scale, "scale"))
    unit: Mapped[str | None] = mapped_column(String(32))
    period_label: Mapped[str | None] = mapped_column(String(64))
    fiscal_year: Mapped[int | None] = mapped_column(Integer)
    fiscal_period: Mapped[FiscalPeriod | None] = mapped_column(str_enum(FiscalPeriod, "fiscal_period"))
    period_end: Mapped[date | None] = mapped_column(Date)
    consolidation: Mapped[Consolidation] = mapped_column(
        str_enum(Consolidation, "consolidation"), default=Consolidation.UNKNOWN
    )
    page_number: Mapped[int | None] = mapped_column(Integer)
    extraction_method: Mapped[ExtractionMethod] = mapped_column(
        str_enum(ExtractionMethod, "extraction_method")
    )
    confidence: Mapped[float] = mapped_column(Float)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        str_enum(VerificationStatus, "verification_status"), default=VerificationStatus.UNVERIFIED
    )
    verification_note: Mapped[str | None] = mapped_column(Text)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
