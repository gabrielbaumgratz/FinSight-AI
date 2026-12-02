# Deploy

## Imagens

`backend/Dockerfile` tem dois alvos sobre a mesma base (Python 3.12 slim + dependências travadas pelo `uv.lock`):

| Alvo | Comando | Extra |
|---|---|---|
| `api` | `alembic upgrade head` e Uvicorn na porta 8000 | Healthcheck em `/healthz` |
| `worker` | `celery -A app.workers.celery_app worker` | Tesseract para OCR |

Ambas rodam como usuário não-root. Modelos locais (FastEmbed) ficam no volume `/models`, baixados no primeiro uso. `frontend/Dockerfile` gera o build do Vite e serve com Nginx, fazendo proxy de `/api` para o serviço `api` (inclusive o streaming SSE, sem buffering).

## Docker Compose

`docker-compose.yml` sobe `postgres` (pgvector/pgvector:pg17), `redis`, `api`, `worker`, `frontend` e, no perfil `observability`, `jaeger`. As portas ficam presas a `127.0.0.1`.

## Checklist de produção

- [ ] `FINSIGHT_ENVIRONMENT=production` e `FINSIGHT_JWT_SECRET` forte (a API não sobe sem ele)
- [ ] `FINSIGHT_COOKIE_SECURE=true` atrás de HTTPS
- [ ] `FINSIGHT_CORS_ORIGINS` só com o domínio do frontend
- [ ] `FINSIGHT_ALLOW_MOCK_PROVIDERS=false`
- [ ] Chave do provedor de LLM configurada como segredo (Docker secrets, Secrets Manager, Vault)
- [ ] Backup do volume do PostgreSQL e do storage de arquivos
- [ ] `FINSIGHT_OTEL_ENABLED=true` apontando para o coletor de traces
- [ ] Rodar `python -m app.evaluation.runner` depois de trocar modelo ou parâmetros de busca

## Escala

| Gargalo | Primeira resposta |
|---|---|
| Ingestão lenta | Mais réplicas do `worker` (cada job trava sua linha com `FOR UPDATE SKIP LOCKED`) |
| Latência do reranker | Menos candidatos (`candidates_to_rerank`) ou reranker hospedado |
| Busca vetorial com milhões de chunks | Ajustar `m`/`ef_search`, particionar `chunk_embeddings` por organização, ou trocar o repositório de busca (a interface do módulo `retrieval` permite) |
| Storage local | Implementar o backend S3 na interface de `app/integrations/storage.py` |

## CI

`.github/workflows/ci.yml` roda, a cada push e pull request:

1. Backend: lint (ruff), formatação, todos os testes contra `pgvector/pgvector:pg17`, `alembic check` (modelos e migrações em sincronia) e a avaliação de recuperação com modelos locais; o relatório vira artefato do job.
2. Frontend: lint, typecheck, testes (Vitest) e build.
3. Build das três imagens Docker.
