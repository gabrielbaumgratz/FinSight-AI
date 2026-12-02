"""Fluxo completo pela API com Postgres real: upload -> ingestão -> busca -> resposta citada.

Usa embeddings mock (hash) e LLM mock extrativo para rodar sem rede; o caminho de código é o
mesmo dos provedores reais.
"""

import json
from pathlib import Path

import pytest

from app.evaluation.corpus import CORPUS_DIR
from tests.helpers import register

pytestmark = pytest.mark.integration
NW2024 = CORPUS_DIR / "northwind_annual_report_2024.pdf"
SOLACE_Q2 = CORPUS_DIR / "solace_renewables_q2_2025_report.pdf"


async def upload(client, headers, path: Path, **form):
    with path.open("rb") as fh:
        r = await client.post(
            "/api/v1/documents",
            headers=headers,
            files={"file": (path.name, fh, "application/pdf")},
            data=form,
        )
    assert r.status_code == 202, r.text
    return r.json()


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n") if ": " in line)
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def test_upload_ingest_search_and_answer(client):
    user = await register(client, "analyst@example.com")
    h = user["headers"]
    body = await upload(client, h, NW2024)
    doc_id, job_id = body["document"]["id"], body["job"]["id"]

    job = (await client.get(f"/api/v1/jobs/{job_id}", headers=h)).json()
    assert job["status"] == "succeeded", job
    doc = (await client.get(f"/api/v1/documents/{doc_id}", headers=h)).json()
    assert doc["status"] == "ready"
    assert doc["fiscal_year"] == 2024
    assert doc["company"]["name"] == "Northwind Analytics Inc."
    meta = doc["current_version"]["extracted_metadata"]
    assert meta["chunks"] > 3 and meta["embedding_is_mock"] is True

    pages = (await client.get(f"/api/v1/documents/{doc_id}/pages", headers=h)).json()
    assert [p["page_number"] for p in pages] == [1, 2, 3]

    metrics = (await client.get("/api/v1/metrics", headers=h, params={"document_id": doc_id})).json()
    revenue = [m for m in metrics if m["metric_type"] == "revenue" and m["fiscal_year"] == 2024]
    assert revenue and float(revenue[0]["value"]) == 1_141_300_000
    assert revenue[0]["verification_status"] == "source_verified"
    assert revenue[0]["page_number"] == 3

    search = (
        await client.post(
            "/api/v1/retrieval/search", headers=h, json={"query": "Why did revenue decline in 2024?"}
        )
    ).json()
    assert search["hits"], search
    assert any("Harbor Retail Group" in hit["content"] for hit in search["hits"][:3])
    assert search["trace"]["fallbacks"] == []

    conv = (
        await client.post("/api/v1/conversations", headers=h, json={"scope": {"document_ids": [doc_id]}})
    ).json()
    r = await client.post(
        f"/api/v1/conversations/{conv['id']}/messages",
        headers=h,
        json={"content": "Why did Northwind revenue decline in 2024?"},
    )
    assert r.status_code == 200
    events = parse_sse(r.text)
    names = [e for e, _ in events]
    assert names[0] == "meta" and names[-1] == "done"
    meta_ev = events[0][1]
    assert meta_ev["provider"]["is_mock"] is True
    cites = next(d for e, d in events if e == "citations")
    assert cites["citations"], cites
    assert all(c["document_id"] == doc_id for c in cites["citations"])
    assert all(c["page_number"] in (1, 2, 3) for c in cites["citations"])

    detail = (await client.get(f"/api/v1/conversations/{conv['id']}", headers=h)).json()
    assistant = detail["messages"][-1]
    assert assistant["status"] == "complete" and assistant["is_mock"] is True
    assert assistant["citations"][0]["excerpt"]


async def test_unanswerable_question_returns_insufficient_evidence(client):
    user = await register(client, "u2@example.com")
    h = user["headers"]
    body = await upload(client, h, NW2024)
    conv = (
        await client.post(
            "/api/v1/conversations", headers=h, json={"scope": {"document_ids": [body["document"]["id"]]}}
        )
    ).json()
    r = await client.post(
        f"/api/v1/conversations/{conv['id']}/messages",
        headers=h,
        json={"content": "What is the population of Mars colonies?"},
    )
    done = parse_sse(r.text)[-1]
    assert done[0] == "done"
    assert done[1]["grounding_status"] in ("insufficient_evidence", "failed_validation")


async def test_retrieval_never_crosses_organizations(client):
    a = await register(client, "a@example.com", "Org A")
    b = await register(client, "b@example.com", "Org B")
    doc_a = (await upload(client, a["headers"], NW2024))["document"]["id"]
    # B tenta buscar forçando o document_id de A nos filtros.
    r = await client.post(
        "/api/v1/retrieval/search",
        headers=b["headers"],
        json={"query": "Harbor Retail Group revenue", "filters": {"document_ids": [doc_a]}},
    )
    assert r.status_code == 200 and r.json()["hits"] == []
    assert (await client.get(f"/api/v1/documents/{doc_a}", headers=b["headers"])).status_code == 404
    assert (await client.get(f"/api/v1/documents/{doc_a}/file", headers=b["headers"])).status_code == 404
    conv = await client.post(
        "/api/v1/conversations", headers=b["headers"], json={"scope": {"document_ids": [doc_a]}}
    )
    assert conv.status_code == 404


async def test_duplicate_upload_conflict_and_invalid_file(client):
    user = await register(client, "dup@example.com")
    await upload(client, user["headers"], NW2024)
    with NW2024.open("rb") as fh:
        r = await client.post(
            "/api/v1/documents", headers=user["headers"], files={"file": (NW2024.name, fh, "application/pdf")}
        )
    assert r.status_code == 409 and r.json()["existing_document_id"]
    r = await client.post(
        "/api/v1/documents",
        headers=user["headers"],
        files={"file": ("fake.pdf", b"MZ\x90\x00 not a pdf", "application/pdf")},
    )
    assert r.status_code == 422


async def test_prompt_injection_text_is_flagged(client):
    user = await register(client, "inj@example.com")
    body = await upload(client, user["headers"], SOLACE_Q2)
    chunks = (
        await client.get(f"/api/v1/documents/{body['document']['id']}/chunks", headers=user["headers"])
    ).json()["items"]
    flagged = [c for c in chunks if c["metadata"]["injection_signals"]]
    assert flagged, "instrução embutida deveria ser sinalizada"


async def test_viewer_cannot_upload(client):
    owner = await register(client, "own@example.com")
    await register(client, "view@example.com")
    await client.post(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=owner["headers"],
        json={"email": "view@example.com", "role": "viewer"},
    )
    login = await client.post(
        "/api/v1/auth/login", json={"email": "view@example.com", "password": "Sup3r-secret-pass"}
    )
    vh = {"Authorization": f"Bearer {login.json()['access_token']}", "X-Organization-ID": owner["org_id"]}
    with NW2024.open("rb") as fh:
        r = await client.post(
            "/api/v1/documents", headers=vh, files={"file": (NW2024.name, fh, "application/pdf")}
        )
    assert r.status_code == 403


async def test_reupload_after_delete_is_allowed(client):
    user = await register(client, "again@example.com")
    first = await upload(client, user["headers"], NW2024)
    r = await client.delete(f"/api/v1/documents/{first['document']['id']}", headers=user["headers"])
    assert r.status_code == 204
    second = await upload(client, user["headers"], NW2024)
    assert second["document"]["id"] != first["document"]["id"]
