"""Chaves de API de provedores salvas pela interface, por organização, cifradas no banco.

Regras: a chave só sai em texto claro para o código que chama o provedor ou pela rota de revelar
(que exige a senha do usuário); a listagem devolve apenas se existe e os últimos caracteres.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.errors import ValidationFailedError
from app.models import OrgCredential

# Provedores de LLM que aceitam credencial salva. ollama não usa chave, só endereço.
CREDENTIAL_PROVIDERS = {"anthropic", "openai", "gemini", "custom", "ollama"}
NEEDS_KEY = {"anthropic", "openai", "gemini", "custom"}
NEEDS_BASE_URL = {"custom", "ollama"}


@dataclass(slots=True)
class Credential:
    api_key: str | None
    base_url: str | None


def _check_provider(provider: str) -> None:
    if provider not in CREDENTIAL_PROVIDERS:
        raise ValidationFailedError(f"Provider {provider!r} does not take a saved credential")


async def stored_rows(db: AsyncSession, org_id: uuid.UUID) -> dict[str, OrgCredential]:
    from sqlalchemy import select

    rows = (await db.execute(select(OrgCredential).where(OrgCredential.organization_id == org_id))).scalars()
    return {r.provider: r for r in rows}


async def load_credential(db: AsyncSession, org_id: uuid.UUID, provider: str) -> Credential | None:
    row = await db.get(OrgCredential, (org_id, provider))
    if row is None:
        return None
    key = decrypt_secret(row.api_key_encrypted) if row.api_key_encrypted else None
    return Credential(api_key=key, base_url=row.base_url)


async def save_credential(
    db: AsyncSession,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    provider: str,
    api_key: str | None,
    base_url: str | None,
) -> OrgCredential:
    _check_provider(provider)
    api_key = (api_key or "").strip() or None
    base_url = (base_url or "").strip().rstrip("/") or None
    if base_url and not base_url.startswith(("http://", "https://")):
        raise ValidationFailedError("The address must start with http:// or https://")
    row = await db.get(OrgCredential, (org_id, provider))
    if row is None:
        row = OrgCredential(organization_id=org_id, provider=provider)
        db.add(row)
    if api_key is not None:  # campo vazio mantém a chave atual; para apagar use a rota de remover
        row.api_key_encrypted = encrypt_secret(api_key)
        row.key_hint = api_key[-4:]
    if base_url is not None or provider in NEEDS_BASE_URL:
        row.base_url = base_url
    if provider in NEEDS_KEY and row.api_key_encrypted is None:
        raise ValidationFailedError("Enter the API key")
    if provider in NEEDS_BASE_URL and not row.base_url:
        raise ValidationFailedError("Enter the server address")
    row.updated_by = user_id
    return row


async def delete_credential(db: AsyncSession, org_id: uuid.UUID, provider: str) -> bool:
    _check_provider(provider)
    row = await db.get(OrgCredential, (org_id, provider))
    if row is None:
        return False
    await db.delete(row)
    return True
