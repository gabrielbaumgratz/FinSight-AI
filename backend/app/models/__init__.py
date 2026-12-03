"""Importa todos os modelos para registrar no metadata (Alembic e create_all em testes)."""

from app.models.conversations import Citation, Conversation, Message
from app.models.documents import (
    ChunkEmbedding,
    Company,
    Document,
    DocumentChunk,
    DocumentPage,
    DocumentVersion,
    EmbeddingModel,
    ProcessingJob,
)
from app.models.financial import FinancialMetric
from app.models.identity import (
    OrgAISettings,
    Organization,
    OrganizationMembership,
    OrgCredential,
    RefreshToken,
    User,
    UserPreferences,
)
from app.models.ops import AuditLog, EvaluationResult, EvaluationRun

__all__ = [
    "AuditLog",
    "ChunkEmbedding",
    "Citation",
    "Company",
    "Conversation",
    "Document",
    "DocumentChunk",
    "DocumentPage",
    "DocumentVersion",
    "EmbeddingModel",
    "EvaluationResult",
    "EvaluationRun",
    "FinancialMetric",
    "Message",
    "OrgAISettings",
    "OrgCredential",
    "Organization",
    "OrganizationMembership",
    "ProcessingJob",
    "RefreshToken",
    "User",
    "UserPreferences",
]
