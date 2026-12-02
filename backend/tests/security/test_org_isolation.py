import pytest

from tests.helpers import register

pytestmark = pytest.mark.integration


async def test_cannot_use_foreign_org_header(client):
    a = await register(client, "a@example.com", "Org A")
    b = await register(client, "b@example.com", "Org B")
    headers = {"Authorization": a["headers"]["Authorization"], "X-Organization-ID": b["org_id"]}
    r = await client.get(f"/api/v1/organizations/{b['org_id']}/members", headers=headers)
    assert r.status_code == 404  # não revela existência


async def test_viewer_cannot_add_members(client):
    owner = await register(client, "owner@example.com")
    await register(client, "viewer@example.com")
    r = await client.post(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=owner["headers"],
        json={"email": "viewer@example.com", "role": "viewer"},
    )
    assert r.status_code == 201
    login = await client.post(
        "/api/v1/auth/login", json={"email": "viewer@example.com", "password": "Sup3r-secret-pass"}
    )
    vh = {"Authorization": f"Bearer {login.json()['access_token']}"}
    r = await client.post(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=vh,
        json={"email": "owner@example.com", "role": "admin"},
    )
    assert r.status_code == 403


async def test_last_owner_cannot_be_removed(client):
    owner = await register(client, "solo@example.com")
    r = await client.delete(
        f"/api/v1/organizations/{owner['org_id']}/members/{owner['user_id']}", headers=owner["headers"]
    )
    assert r.status_code == 403
