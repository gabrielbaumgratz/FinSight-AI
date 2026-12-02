"""Popula uma API em execução com um workspace de demonstração, pelo caminho real da API.

Uso: uv run python scripts/seed_demo.py [--api http://localhost:8000]

Cria (ou reaproveita) o usuário de demonstração abaixo, faz upload dos relatórios do corpus
sintético (empresas fictícias) e espera a indexação. Credenciais só para ambiente local.
"""

import argparse
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.evaluation.corpus import CORPUS_DIR, DOCS

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Demo-research-2026"  # noqa: S105 - credencial local de demonstração
DEMO_NAME = "Demo Analyst"
DEMO_ORG = "Equity Research Desk"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    args = parser.parse_args()
    c = httpx.Client(base_url=f"{args.api}/api/v1", timeout=600)

    r = c.post("/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD})
    if r.status_code == 401:
        r = c.post(
            "/auth/register",
            json={
                "email": DEMO_EMAIL,
                "password": DEMO_PASSWORD,
                "full_name": DEMO_NAME,
                "organization_name": DEMO_ORG,
            },
        )
    r.raise_for_status()
    token = r.json()["access_token"]
    c.headers["Authorization"] = f"Bearer {token}"
    me = c.get("/auth/me").json()
    c.headers["X-Organization-ID"] = me["memberships"][0]["organization"]["id"]

    for spec in DOCS:
        path = CORPUS_DIR / spec["file"]
        with path.open("rb") as fh:
            r = c.post(
                "/documents",
                files={"file": (path.name, fh, "application/pdf")},
                data={"title": spec["title"]},
            )
        if r.status_code == 409:
            print(f"already uploaded: {path.name}")
            continue
        r.raise_for_status()
        job_id = r.json()["job"]["id"]
        for _ in range(300):
            job = c.get(f"/jobs/{job_id}").json()
            if job["status"] in ("succeeded", "failed"):
                break
            time.sleep(1)
        print(f"{path.name}: {job['status']}")
    print(f"login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
