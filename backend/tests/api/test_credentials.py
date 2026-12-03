import pytest
from sqlalchemy import select

from app.core.crypto import decrypt_secret
from app.models import AuditLog, OrgCredential
from tests.helpers import PASSWORD, register

pytestmark = pytest.mark.integration

SECRET = "sk-ant-test-1234567890abcd"


def _info(providers: list[dict], name: str) -> dict:
    return next(p for p in providers if p["kind"] == "llm" and p["name"] == name)


async def test_save_key_is_encrypted_and_masked(client, db_session):
    user = await register(client, "cred1@example.com")
    r = await client.put(
        "/api/v1/settings/credentials/anthropic", headers=user["headers"], json={"api_key": SECRET}
    )
    assert r.status_code == 200, r.text
    info = _info(r.json(), "anthropic")
    assert info["configured"] and info["key_saved"] and info["key_hint"] == SECRET[-4:]
    assert SECRET not in r.text  # nunca devolve a chave
    listing = await client.get("/api/v1/settings/providers", headers=user["headers"])
    assert SECRET not in listing.text

    row = (await db_session.execute(select(OrgCredential))).scalars().one()
    assert SECRET not in row.api_key_encrypted  # cifrada no banco
    assert decrypt_secret(row.api_key_encrypted) == SECRET


async def test_reveal_needs_correct_password_and_is_audited(client, db_session):
    user = await register(client, "cred2@example.com")
    await client.put(
        "/api/v1/settings/credentials/anthropic", headers=user["headers"], json={"api_key": SECRET}
    )
    url = "/api/v1/settings/credentials/anthropic/reveal"

    bad = await client.post(url, headers=user["headers"], json={"password": "wrong-password-123"})
    assert bad.status_code == 403
    assert SECRET not in bad.text

    ok = await client.post(url, headers=user["headers"], json={"password": PASSWORD})
    assert ok.status_code == 200 and ok.json()["api_key"] == SECRET

    actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
    assert "settings.credential_reveal" in actions and "settings.credential_reveal_denied" in actions


async def test_viewer_cannot_save_or_reveal(client):
    owner = await register(client, "cred3@example.com")
    await register(client, "cred3v@example.com")
    await client.post(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=owner["headers"],
        json={"email": "cred3v@example.com", "role": "viewer"},
    )
    login = await client.post(
        "/api/v1/auth/login", json={"email": "cred3v@example.com", "password": PASSWORD}
    )
    vh = {"Authorization": f"Bearer {login.json()['access_token']}", "X-Organization-ID": owner["org_id"]}
    assert (
        await client.put("/api/v1/settings/credentials/openai", headers=vh, json={"api_key": "sk-x-1234"})
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/settings/credentials/openai/reveal", headers=vh, json={"password": PASSWORD}
        )
    ).status_code == 403


async def test_keys_are_isolated_between_organizations(client):
    a = await register(client, "cred4a@example.com", "Org A")
    b = await register(client, "cred4b@example.com", "Org B")
    await client.put(
        "/api/v1/settings/credentials/gemini", headers=a["headers"], json={"api_key": "AIza-aaaa-9999"}
    )
    info = _info((await client.get("/api/v1/settings/providers", headers=b["headers"])).json(), "gemini")
    assert not info["key_saved"]
    r = await client.post(
        "/api/v1/settings/credentials/gemini/reveal", headers=b["headers"], json={"password": PASSWORD}
    )
    assert r.status_code == 404


async def test_remove_and_validation(client):
    user = await register(client, "cred5@example.com")
    h = user["headers"]
    assert (
        await client.put("/api/v1/settings/credentials/mock", headers=h, json={"api_key": "x"})
    ).status_code == 422
    assert (await client.put("/api/v1/settings/credentials/openai", headers=h, json={})).status_code == 422
    assert (
        await client.put(
            "/api/v1/settings/credentials/ollama", headers=h, json={"base_url": "localhost:11434"}
        )
    ).status_code == 422

    r = await client.put(
        "/api/v1/settings/credentials/ollama", headers=h, json={"base_url": "http://localhost:11434/"}
    )
    assert _info(r.json(), "ollama")["base_url"] == "http://localhost:11434"

    await client.put("/api/v1/settings/credentials/openai", headers=h, json={"api_key": "sk-openai-0001"})
    r = await client.delete("/api/v1/settings/credentials/openai", headers=h)
    assert not _info(r.json(), "openai")["key_saved"]


async def test_saved_key_is_used_by_the_provider(client, db_session):
    from app.services.ai_settings import resolve_selection

    user = await register(client, "cred6@example.com")
    await client.put(
        "/api/v1/settings/credentials/anthropic", headers=user["headers"], json={"api_key": SECRET}
    )
    await client.put(
        "/api/v1/settings/ai",
        headers=user["headers"],
        json={"llm_provider": "anthropic", "llm_model": "claude-opus-5-5"},
    )
    import uuid

    sel = await resolve_selection(db_session, uuid.UUID(user["org_id"]))
    assert sel.llm.api_key == SECRET  # type: ignore[union-attr]
