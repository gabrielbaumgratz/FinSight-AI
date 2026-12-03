"""Resolução das escolhas de IA por organização (provedores, modelos, parâmetros de RAG).

rag_config no banco: {"retrieval": RAGConfig, "embedding_provider", "embedding_model",
"chunking": ChunkingConfig}. Segredos ficam em org_credentials (cifrados), nunca em rag_config.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.generation.llm import get_llm
from app.models import OrgAISettings
from app.rag.config import RAGConfig
from app.rag.pipeline import AISelection
from app.schemas.research import AISettingsOut, AISettingsUpdate, ProviderInfo
from app.services.credentials import NEEDS_BASE_URL, NEEDS_KEY, load_credential

LLM_MODELS = {
    "anthropic": ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"],
    "openai": ["gpt-5", "gpt-5-mini"],
    "gemini": ["gemini-2.5-pro", "gemini-2.5-flash"],
    "custom": [],
    "ollama": [],
    "mock": ["extractive-mock"],
}
EMBEDDING_MODELS = {
    "fastembed": ["BAAI/bge-small-en-v1.5", "BAAI/bge-base-en-v1.5"],
    "openai": ["text-embedding-3-small", "text-embedding-3-large"],
    "voyage": ["voyage-finance-2", "voyage-3"],
    "mock": ["hash-embedding"],
}
RERANKERS = ["cross_encoder", "heuristic", "cohere"]


# Variáveis de ambiente do servidor que habilitam cada provedor (ADR-0008: chaves só no servidor).
ENV_VARS = {
    "anthropic": ["FINSIGHT_ANTHROPIC_API_KEY"],
    "openai": ["FINSIGHT_OPENAI_API_KEY"],
    "gemini": ["FINSIGHT_GEMINI_API_KEY"],
    "ollama": ["FINSIGHT_OLLAMA_BASE_URL"],
    "custom": ["FINSIGHT_CUSTOM_LLM_BASE_URL", "FINSIGHT_CUSTOM_LLM_API_KEY"],
    "voyage": ["FINSIGHT_VOYAGE_API_KEY"],
    "cohere": ["FINSIGHT_COHERE_API_KEY"],
}
LABELS = {
    "gemini": "Google Gemini",
    "anthropic": "Anthropic Claude",
    "openai": "OpenAI",
    "ollama": "Ollama (local)",
}


def provider_catalog(stored: dict | None = None) -> list[ProviderInfo]:
    stored = stored or {}
    s = get_settings()

    def saved(name: str, key: bool = True) -> bool:
        row = stored.get(name)
        return bool(row and (row.api_key_encrypted if key else row.base_url))

    configured = {
        "anthropic": saved("anthropic") or s.anthropic_api_key is not None,
        "openai": saved("openai") or s.openai_api_key is not None,
        "gemini": saved("gemini") or s.gemini_api_key is not None,
        "custom": (saved("custom") and bool(stored["custom"].base_url))
        or bool(s.custom_llm_base_url and s.custom_llm_api_key is not None),
        "ollama": saved("ollama", key=False) or bool(s.ollama_base_url),
        "mock": s.allow_mock_providers,
        "fastembed": True,
        "voyage": s.voyage_api_key is not None,
        "cohere": s.cohere_api_key is not None,
        "cross_encoder": True,
        "heuristic": True,
    }
    out = [
        ProviderInfo(
            kind="llm",
            name=n,
            models=m if n != "ollama" else [s.ollama_model],
            configured=configured[n],
            is_mock=n == "mock",
            env_vars=ENV_VARS.get(n, []),
            label=s.custom_llm_label if n == "custom" else LABELS.get(n),
            allows_custom_model=n in ("custom", "ollama", "openai", "gemini", "anthropic"),
            accepts_saved_key=n in NEEDS_KEY,
            accepts_base_url=n in NEEDS_BASE_URL,
            key_saved=bool(stored.get(n) and stored[n].api_key_encrypted),
            key_hint=stored[n].key_hint if stored.get(n) else None,
            base_url=stored[n].base_url if stored.get(n) else None,
        )
        for n, m in LLM_MODELS.items()
    ]
    out += [
        ProviderInfo(
            kind="embedding",
            name=n,
            models=m,
            configured=configured[n],
            is_mock=n == "mock",
            env_vars=ENV_VARS.get(n, []),
        )
        for n, m in EMBEDDING_MODELS.items()
    ]
    out += [
        ProviderInfo(
            kind="reranker", name=n, models=[], configured=configured[n], env_vars=ENV_VARS.get(n, [])
        )
        for n in RERANKERS
    ]
    return out


async def get_ai_settings(db: AsyncSession, org_id: uuid.UUID) -> AISettingsOut:
    s = get_settings()
    row = await db.get(OrgAISettings, org_id)
    cfg = (row.rag_config if row else {}) or {}
    retrieval = RAGConfig(**cfg.get("retrieval", {}))
    reranker = row.reranker if row else s.default_reranker
    retrieval.reranker = reranker
    return AISettingsOut(
        llm_provider=row.llm_provider if row else s.default_llm_provider,
        llm_model=row.llm_model
        if row
        else (
            s.default_llm_model
            if s.default_llm_provider == "anthropic"
            else LLM_MODELS.get(s.default_llm_provider, [""])[0] or s.ollama_model
        ),
        embedding_provider=cfg.get("embedding_provider", s.default_embedding_provider),
        embedding_model=cfg.get("embedding_model")
        or (
            s.default_embedding_model
            if cfg.get("embedding_provider", s.default_embedding_provider) == "fastembed"
            else EMBEDDING_MODELS[cfg.get("embedding_provider", s.default_embedding_provider)][0]
        ),
        reranker=reranker,
        rag_config=retrieval,
    )


async def update_ai_settings(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, body: AISettingsUpdate
) -> AISettingsOut:
    current = await get_ai_settings(db, org_id)
    data = current.model_dump()
    data.update({k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None})
    merged = AISettingsOut(**data)
    if (
        merged.llm_provider not in LLM_MODELS
        or merged.embedding_provider not in EMBEDDING_MODELS
        or merged.reranker not in RERANKERS
    ):
        from app.core.errors import ValidationFailedError

        raise ValidationFailedError("Unknown provider")
    row = await db.get(OrgAISettings, org_id)
    if row is None:
        row = OrgAISettings(organization_id=org_id)
        db.add(row)
    existing = dict(row.rag_config or {})
    row.llm_provider, row.llm_model, row.reranker = (merged.llm_provider, merged.llm_model, merged.reranker)
    row.rag_config = {
        **existing,
        "retrieval": merged.rag_config.model_dump(mode="json"),
        "embedding_provider": merged.embedding_provider,
        "embedding_model": merged.embedding_model,
    }
    row.updated_by = user_id
    return merged


async def resolve_selection(
    db: AsyncSession, org_id: uuid.UUID, overrides: dict | None = None, need_llm: bool = True
) -> AISelection:
    settings = await get_ai_settings(db, org_id)
    cfg = settings.rag_config
    if overrides:
        cfg = RAGConfig(**{**cfg.model_dump(), **overrides})
    llm = None
    if need_llm:
        creds = await load_credential(db, org_id, settings.llm_provider)
        llm = get_llm(settings.llm_provider, settings.llm_model, creds)
    return AISelection(
        llm=llm,  # type: ignore[arg-type]
        embedding_provider=settings.embedding_provider,
        embedding_model=settings.embedding_model,
        config=cfg,
    )
