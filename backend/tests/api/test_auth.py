import pytest

from tests.helpers import PASSWORD, register

pytestmark = pytest.mark.integration


async def test_register_login_me_flow(client):
    user = await register(client, "ana@example.com")
    r = await client.post("/api/v1/auth/login", json={"email": "ANA@example.com", "password": PASSWORD})
    assert r.status_code == 200
    assert "finsight_refresh" in r.cookies
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {user['token']}"})
    assert me.json()["email"] == "ana@example.com"
    assert me.json()["memberships"][0]["role"] == "owner"


async def test_duplicate_email_conflict(client):
    await register(client, "dup@example.com")
    r = await client.post(
        "/api/v1/auth/register", json={"email": "dup@example.com", "password": PASSWORD, "full_name": "Dup"}
    )
    assert r.status_code == 409
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_wrong_password_and_unknown_user_same_error(client):
    await register(client, "bob@example.com")
    a = await client.post(
        "/api/v1/auth/login", json={"email": "bob@example.com", "password": "Wrong-pass-123"}
    )
    b = await client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "Wrong-pass-123"}
    )
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"] == b.json()["detail"]


async def test_weak_password_rejected(client):
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "password": "onlyletters", "full_name": "W"},
    )
    assert r.status_code == 422


async def test_refresh_rotation_and_reuse_detection(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "refresh_reuse_leeway_seconds", 0)
    await register(client, "rot@example.com")
    login = await client.post("/api/v1/auth/login", json={"email": "rot@example.com", "password": PASSWORD})
    old = login.cookies["finsight_refresh"]
    client.cookies.clear()
    r1 = await client.post("/api/v1/auth/refresh", cookies={"finsight_refresh": old})
    assert r1.status_code == 200
    client.cookies.clear()
    # Sem tolerância: reusar o token antigo revoga a família inteira.
    import asyncio

    await asyncio.sleep(1.1)
    r2 = await client.post("/api/v1/auth/refresh", cookies={"finsight_refresh": old})
    assert r2.status_code == 401
    new = r1.cookies["finsight_refresh"]
    client.cookies.clear()
    r3 = await client.post("/api/v1/auth/refresh", cookies={"finsight_refresh": new})
    assert r3.status_code == 401


async def test_concurrent_refresh_within_leeway_keeps_session(client):
    await register(client, "tabs@example.com")
    login = await client.post("/api/v1/auth/login", json={"email": "tabs@example.com", "password": PASSWORD})
    old = login.cookies["finsight_refresh"]
    client.cookies.clear()
    # Duas abas renovando com o mesmo cookie quase ao mesmo tempo: ambas funcionam.
    a = await client.post("/api/v1/auth/refresh", cookies={"finsight_refresh": old})
    client.cookies.clear()
    b = await client.post("/api/v1/auth/refresh", cookies={"finsight_refresh": old})
    assert a.status_code == 200 and b.status_code == 200


async def test_protected_route_requires_token(client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    bad = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401


async def test_rate_limit_on_auth(client):
    codes = []
    for _ in range(12):
        r = await client.post(
            "/api/v1/auth/login",
            headers={"x-test-rate-limit": "1"},
            json={"email": "x@example.com", "password": "Wrong-pass-123"},
        )
        codes.append(r.status_code)
    assert 429 in codes


async def test_session_endpoints_not_limited_like_login(client):
    user = await register(client, "reload@example.com")
    h = {"Authorization": f"Bearer {user['token']}", "x-test-rate-limit": "1"}
    codes = [(await client.get("/api/v1/auth/me", headers=h)).status_code for _ in range(15)]
    assert codes.count(200) == 15
