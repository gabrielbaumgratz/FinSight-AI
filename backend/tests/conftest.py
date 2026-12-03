"""Fixtures globais.

Testes de integração usam PostgreSQL real com pgvector:
- CI / Docker: FINSIGHT_TEST_DATABASE_URL (psycopg) aponta para o serviço Postgres.
- Dev local sem Docker: sobe o Postgres embutido do pacote pgserver.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("FINSIGHT_ENVIRONMENT", "test")
os.environ.setdefault("FINSIGHT_REDIS_URL", "")
os.environ.setdefault("FINSIGHT_CELERY_TASK_ALWAYS_EAGER", "true")
os.environ.setdefault("FINSIGHT_LOG_JSON", "false")
os.environ.setdefault("FINSIGHT_LOG_LEVEL", "WARNING")
os.environ.setdefault("FINSIGHT_DEFAULT_EMBEDDING_PROVIDER", "mock")
os.environ.setdefault("FINSIGHT_DEFAULT_LLM_PROVIDER", "mock")
os.environ.setdefault("FINSIGHT_DEFAULT_RERANKER", "heuristic")
os.environ.setdefault("FINSIGHT_JWT_SECRET", "test-secret-test-secret-test-secret-123")


def _resolve_test_db() -> str | None:
    url = os.environ.get("FINSIGHT_TEST_DATABASE_URL")
    if url:
        return url
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import local_pg  # type: ignore

        srv = local_pg.get_server()
        local_pg.ensure_database(srv, "finsight_test")
        base = srv.get_uri().rsplit("/", 1)[0]
        return base.replace("postgresql://", "postgresql+psycopg://") + "/finsight_test"
    except Exception:
        return None


TEST_DB_SYNC = _resolve_test_db()
if TEST_DB_SYNC:
    os.environ["FINSIGHT_DATABASE_URL_SYNC"] = TEST_DB_SYNC
    os.environ["FINSIGHT_DATABASE_URL"] = TEST_DB_SYNC.replace("+psycopg", "+asyncpg")
os.environ.setdefault("FINSIGHT_STORAGE_DIR", str(ROOT / ".test_storage"))


def pytest_collection_modifyitems(config, items):
    if TEST_DB_SYNC:
        return
    skip = pytest.mark.skip(reason="PostgreSQL de teste indisponível")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def migrated_db():
    """Aplica as migrações Alembic do zero (testa as migrações a cada execução)."""
    import sqlalchemy as sa
    from alembic import command
    from alembic.config import Config

    engine = sa.create_engine(TEST_DB_SYNC)
    with engine.begin() as conn:
        conn.execute(sa.text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_SYNC)
    command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def clean_db(migrated_db):
    import sqlalchemy as sa

    from app.database.base import Base

    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with migrated_db.begin() as conn:
        conn.execute(sa.text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    yield migrated_db


@pytest.fixture
async def client(clean_db):
    import httpx

    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def db_session(client):
    from app.database.session import get_async_sessionmaker

    async with get_async_sessionmaker()() as session:
        yield session
