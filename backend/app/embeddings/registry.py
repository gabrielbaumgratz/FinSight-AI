"""Registro de modelos de embedding no banco + índice HNSW parcial por modelo (ADR-0002)."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.embeddings.base import EmbeddingModelRef
from app.models import EmbeddingModel


def index_name(model: EmbeddingModel) -> str:
    return f"ix_emb_hnsw_{model.id.hex[:12]}"


def ensure_model(session: Session, ref: EmbeddingModelRef) -> EmbeddingModel:
    """Idempotente: cria a linha do modelo e o índice parcial se ainda não existirem."""
    model = session.scalar(
        select(EmbeddingModel).where(
            EmbeddingModel.provider == ref.provider,
            EmbeddingModel.model_name == ref.model_name,
            EmbeddingModel.model_version == ref.model_version,
        )
    )
    if model is None:
        model = EmbeddingModel(
            provider=ref.provider,
            model_name=ref.model_name,
            model_version=ref.model_version,
            dimensions=ref.dimensions,
        )
        session.add(model)
        session.flush()
    dims = int(model.dimensions)
    # Valores interpolados vêm do banco (int e UUID), não de entrada do usuário.
    session.execute(
        text(
            f"CREATE INDEX IF NOT EXISTS {index_name(model)} ON chunk_embeddings "
            f"USING hnsw ((embedding::vector({dims})) vector_cosine_ops) "
            f"WITH (m = 16, ef_construction = 64) "
            f"WHERE embedding_model_id = '{model.id}'"
        )
    )
    session.commit()
    return model
