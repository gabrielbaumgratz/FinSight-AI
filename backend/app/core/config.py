"""Configuração central da aplicação, lida de variáveis de ambiente (prefixo FINSIGHT_)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FINSIGHT_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "FinSight AI"
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:5173"]

    # Banco
    database_url: str = "postgresql+asyncpg://finsight:finsight@localhost:5432/finsight"
    database_url_sync: str = "postgresql+psycopg://finsight:finsight@localhost:5432/finsight"
    db_pool_size: int = 10

    # Redis / Celery. redis_url vazio => cache e rate limit em memória (apenas dev local).
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_task_always_eager: bool = False

    # Segurança
    jwt_secret: SecretStr = SecretStr("change-me-in-production-at-least-32-bytes!!")
    jwt_algorithm: str = "HS256"
    # Chave Fernet para cifrar chaves de API salvas pela interface. Vazio: derivada do jwt_secret.
    credentials_key: SecretStr | None = None
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    # Tolerância para duas renovações simultâneas (abas, recarga rápida). Reuso fora dela revoga a família.
    refresh_reuse_leeway_seconds: int = 10
    cookie_secure: bool = False

    # Upload
    storage_dir: Path = Path("./storage")
    max_upload_mb: int = 50
    max_pdf_pages: int = 1500

    # Rate limits (requisições por janela)
    rate_limit_default: str = "300/minute"
    rate_limit_auth: str = "10/minute"
    rate_limit_upload: str = "30/minute"
    rate_limit_generation: str = "30/minute"

    # Provedores de IA. Chaves só no servidor (ADR-0008).
    default_llm_provider: str = "anthropic"
    default_llm_model: str = "claude-opus-5-5"
    fast_llm_model: str = "claude-haiku-5-5"
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    openai_base_url: str | None = None
    ollama_base_url: str | None = None
    gemini_api_key: SecretStr | None = None
    # Qualquer servidor compatível com a API da OpenAI (DeepSeek, Groq, OpenRouter, Mistral, vLLM...).
    custom_llm_base_url: str | None = None
    custom_llm_api_key: SecretStr | None = None
    custom_llm_label: str = "Custom"
    ollama_model: str = "llama3.2"
    voyage_api_key: SecretStr | None = None
    cohere_api_key: SecretStr | None = None
    default_embedding_provider: str = "fastembed"
    default_embedding_model: str = "BAAI/bge-small-en-v1.5"
    default_reranker: str = "cross_encoder"
    allow_mock_providers: bool = True
    model_cache_dir: Path = Path("./.model_cache")

    # Observabilidade
    log_level: str = "INFO"
    log_json: bool = True
    otel_enabled: bool = False
    otel_exporter_endpoint: str = "http://localhost:4318"

    @field_validator(
        "credentials_key",
        "anthropic_api_key",
        "openai_api_key",
        "gemini_api_key",
        "custom_llm_api_key",
        "voyage_api_key",
        "cohere_api_key",
        mode="before",
    )
    @classmethod
    def _blank_secret_is_none(cls, v):
        # .env.example e docker-compose passam chaves vazias; vazio significa "não configurado".
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str) and not v.startswith("["):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_for_production(self) -> None:
        secret = self.jwt_secret.get_secret_value()
        if self.is_production and (len(secret) < 32 or secret.startswith("change-me")):
            raise RuntimeError("FINSIGHT_JWT_SECRET precisa ser definido com 32+ bytes em produção")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_for_production()
    return settings
