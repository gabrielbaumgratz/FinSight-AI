"""Helpers de teste para criar usuários autenticados e cabeçalhos."""

import httpx

PASSWORD = "Sup3r-secret-pass"


async def register(client: httpx.AsyncClient, email: str, org_name: str = "Acme Research") -> dict:
    r = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": email.split("@")[0],
            "organization_name": org_name,
        },
    )
    assert r.status_code == 201, r.text
    token = r.json()["access_token"]
    me = (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})).json()
    org_id = me["memberships"][0]["organization"]["id"]
    return {
        "token": token,
        "org_id": org_id,
        "user_id": me["id"],
        "headers": {"Authorization": f"Bearer {token}", "X-Organization-ID": org_id},
    }
