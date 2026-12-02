"""Enums de domínio compartilhados entre ORM, schemas e pipeline."""

from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"

    @property
    def rank(self) -> int:
        return {"viewer": 0, "analyst": 1, "admin": 2, "owner": 3}[self.value]


class DocumentType(StrEnum):
    ANNUAL_REPORT = "annual_report"
    QUARTERLY_REPORT = "quarterly_report"
    FINANCIAL_STATEMENT = "financial_statement"
    EARNINGS_PRESENTATION = "earnings_presentation"
    MANAGEMENT_REPORT = "management_report"
    RESEARCH = "research"
    DISCLOSURE = "disclosure"
    OTHER = "other"


class FiscalPeriod(StrEnum):
    FY = "FY"
    Q1 = "Q1"
    Q2 = "Q2"
    Q3 = "Q3"
    Q4 = "Q4"
    H1 = "H1"
    H2 = "H2"


class ProcessingStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ChunkLevel(StrEnum):
    PARENT = "parent"
    CHILD = "child"


class ChunkType(StrEnum):
    TEXT = "text"
    TABLE = "table"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class MessageStatus(StrEnum):
    STREAMING = "streaming"
    COMPLETE = "complete"
    FAILED = "failed"


class GroundingStatus(StrEnum):
    GROUNDED = "grounded"
    PARTIALLY_GROUNDED = "partially_grounded"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    FAILED_VALIDATION = "failed_validation"


class MetricType(StrEnum):
    REVENUE = "revenue"
    OPERATING_INCOME = "operating_income"
    NET_INCOME = "net_income"
    EBITDA = "ebitda"
    TOTAL_ASSETS = "total_assets"
    TOTAL_LIABILITIES = "total_liabilities"
    TOTAL_DEBT = "total_debt"
    OPERATING_CASH_FLOW = "operating_cash_flow"
    OPERATING_EXPENSES = "operating_expenses"
    GROSS_PROFIT = "gross_profit"


class Scale(StrEnum):
    UNITS = "units"
    THOUSANDS = "thousands"
    MILLIONS = "millions"
    BILLIONS = "billions"


class Consolidation(StrEnum):
    CONSOLIDATED = "consolidated"
    NON_CONSOLIDATED = "non_consolidated"
    UNKNOWN = "unknown"


class ExtractionMethod(StrEnum):
    TABLE = "table"
    PATTERN = "pattern"
    LLM = "llm"


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    SOURCE_VERIFIED = "source_verified"
    USER_VERIFIED = "user_verified"
    REJECTED = "rejected"
