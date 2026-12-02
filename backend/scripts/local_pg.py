"""PostgreSQL 16 + pgvector embutido (pacote pgserver) para dev/testes sem Docker.

Uso: uv run python scripts/local_pg.py [start|stop|uri]
Não é usado em produção; o Docker Compose usa a imagem oficial pgvector/pgvector.
"""

import sys
from pathlib import Path

import pgserver

DATA_DIR = Path(__file__).resolve().parent.parent / ".pgdata"


def get_server():
    return pgserver.get_server(str(DATA_DIR), cleanup_mode=None)


def ensure_database(srv, name: str) -> None:
    exists = srv.psql(f"SELECT 1 FROM pg_database WHERE datname = '{name}';")
    if "1 row" not in exists:
        srv.psql(f"CREATE DATABASE {name};")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    srv = get_server()
    if cmd == "stop":
        srv.cleanup()
        print("stopped")
    else:
        for db in ("finsight", "finsight_test"):
            ensure_database(srv, db)
        print(srv.get_uri())
