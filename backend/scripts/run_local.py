"""Sobe a API localmente SEM Docker: Postgres+pgvector embutido, cache em memória e Celery eager.

Uso (de backend/): uv run python scripts/run_local.py [--port 8000]

- Postgres 16 + pgvector via pacote pgserver (dados em backend/.pgdata).
- Sem Redis: cache e rate limit em memória; tarefas Celery rodam no próprio processo, ou
  num worker separado com --worker (broker em pastas do sistema de arquivos).
- Provedores vêm do .env / ambiente; sem chave de LLM, use FINSIGHT_DEFAULT_LLM_PROVIDER=mock.
Para produção use o Docker Compose.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import local_pg  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--worker",
        action="store_true",
        help="processa uploads num worker Celery separado (broker em arquivos) em vez de no request",
    )
    args = parser.parse_args()

    srv = local_pg.get_server()
    local_pg.ensure_database(srv, "finsight")
    base = srv.get_uri().rsplit("/", 1)[0]
    env = {
        **os.environ,
        "FINSIGHT_DATABASE_URL_SYNC": base.replace("postgresql://", "postgresql+psycopg://") + "/finsight",
        "FINSIGHT_DATABASE_URL": base.replace("postgresql://", "postgresql+asyncpg://") + "/finsight",
        "FINSIGHT_REDIS_URL": "",
        "FINSIGHT_CELERY_TASK_ALWAYS_EAGER": "false" if args.worker else "true",
        "FINSIGHT_CELERY_BROKER_URL": "filesystem://",
        "FINSIGHT_LOG_JSON": os.environ.get("FINSIGHT_LOG_JSON", "false"),
    }
    env.setdefault("FINSIGHT_JWT_SECRET", "local-dev-secret-local-dev-secret-0123456789")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True)
    worker = None
    if args.worker:
        worker = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "celery",
                "-A",
                "app.workers.celery_app",
                "worker",
                "--pool=solo",
                "--loglevel=INFO",
            ],
            cwd=ROOT,
            env=env,
        )
    subprocess.run(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(args.port), "--host", "127.0.0.1"],
        cwd=ROOT,
        env=env,
        check=False,
    )
    if worker is not None:
        worker.terminate()


if __name__ == "__main__":
    main()
