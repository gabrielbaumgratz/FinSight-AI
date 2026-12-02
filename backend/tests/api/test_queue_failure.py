import pytest

from app.evaluation.corpus import CORPUS_DIR
from tests.helpers import register

pytestmark = pytest.mark.integration


async def test_upload_fails_cleanly_when_queue_is_down(client, monkeypatch):
    from app.workers import tasks

    def boom(*_a, **_k):
        raise ConnectionError("broker down")

    monkeypatch.setattr(tasks.ingest_document_version, "delay", boom)
    user = await register(client, "queue@example.com")
    path = CORPUS_DIR / "meridian_foods_annual_report_2024.pdf"
    with path.open("rb") as fh:
        r = await client.post(
            "/api/v1/documents", headers=user["headers"], files={"file": (path.name, fh, "application/pdf")}
        )
    assert r.status_code == 503
    docs = (await client.get("/api/v1/documents", headers=user["headers"])).json()["items"]
    assert docs[0]["status"] == "failed"
    assert docs[0]["current_version"]["error_code"] == "queue_unavailable"
