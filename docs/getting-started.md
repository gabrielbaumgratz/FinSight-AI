# Primeiros passos

Há dois jeitos de rodar o FinSight AI: com Docker (recomendado, igual à produção) ou localmente sem Docker (útil em máquinas Windows sem WSL).

## Opção A — Docker Compose

Requisitos: Docker Desktop (ou Docker Engine + Compose v2).

```bash
cp .env.example .env
# gere um segredo e cole em FINSIGHT_JWT_SECRET
python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up --build
```

| Serviço | Endereço |
|---|---|
| Frontend | http://localhost:8080 |
| API + OpenAPI | http://localhost:8000/api/v1/docs |
| Jaeger (opcional) | `docker compose --profile observability up` → http://localhost:16686 |

O contêiner `api` aplica as migrações (`alembic upgrade head`) ao subir. O `worker` processa os uploads com Celery e tem Tesseract instalado para OCR.

Sem chave de LLM, defina `FINSIGHT_DEFAULT_LLM_PROVIDER=mock` no `.env`: as respostas passam a vir do provedor extrativo determinístico, rotulado como **Mock provider** em toda a interface. Embeddings e reranking continuam reais (modelos locais).

## Opção B — local, sem Docker

Requisitos: Python 3.12 com [uv](https://docs.astral.sh/uv/), Node 22+.

```bash
cd backend
uv sync
uv run python scripts/run_local.py --worker # API em http://localhost:8000 + worker Celery
```

`run_local.py` sobe um PostgreSQL 16 + pgvector embutido (pacote `pgserver`, dados em `backend/.pgdata`), aplica as migrações e inicia a API. Sem Redis: cache e rate limit ficam em memória. Com `--worker`, um worker Celery separado processa os uploads usando um broker em pastas do sistema de arquivos (no Windows exige o `pywin32`, já incluído nas dependências de desenvolvimento); sem `--worker`, as tarefas rodam dentro da própria requisição (modo eager). Serve para desenvolvimento e demonstração, não para produção.

Em outro terminal:

```bash
cd frontend
npm install
npm run dev                                  # http://localhost:5173 (proxy de /api para :8000)
```

### Dados de demonstração

Com a API rodando:

```bash
cd backend
uv run python scripts/seed_demo.py
```

Cria o usuário `demo@example.com` / `Demo-research-2026` (apenas para uso local) e envia os 7 relatórios do corpus sintético pela API real. Todas as empresas do corpus são fictícias.

## Configuração

Todas as variáveis têm o prefixo `FINSIGHT_` e estão documentadas em [`.env.example`](../.env.example) e em `backend/app/core/config.py`.

| Variável | Padrão | Para quê |
|---|---|---|
| `FINSIGHT_DEFAULT_LLM_PROVIDER` | `anthropic` | `anthropic`, `openai`, `gemini`, `custom`, `ollama` ou `mock` |
| `FINSIGHT_ANTHROPIC_API_KEY` | — | Chave da Anthropic (modelo padrão `claude-opus-5-5`) |
| `FINSIGHT_GEMINI_API_KEY` | — | Chave do Google Gemini (modelos `gemini-2.5-pro`, `gemini-2.5-flash` ou qualquer nome digitado em Configurações) |
| `FINSIGHT_CUSTOM_LLM_BASE_URL` e `_API_KEY` | — | Qualquer serviço compatível com a API da OpenAI (DeepSeek, Groq, OpenRouter, Mistral, vLLM). Escolha "Custom" em Configurações e digite o modelo |
| `FINSIGHT_OLLAMA_BASE_URL` | — | Ex.: `http://localhost:11434` para um modelo local |
| `FINSIGHT_DEFAULT_EMBEDDING_PROVIDER` | `fastembed` | `fastembed` (local), `openai`, `voyage`, `mock` |
| `FINSIGHT_DEFAULT_RERANKER` | `cross_encoder` | `cross_encoder` (local), `heuristic`, `cohere` |
| `FINSIGHT_MAX_UPLOAD_MB` | `50` | Limite de upload |

As chaves nunca chegam ao frontend; a tela de Settings mostra apenas se cada provedor está configurado ([ADR-0008](decisions/0008-provider-secrets-env-only.md)).

## Testes

```bash
cd backend && uv run pytest            # unitários, API, segurança e RAG ponta a ponta (Postgres real)
cd backend && uv run ruff check app tests scripts
cd frontend && npm run typecheck && npm run lint && npm run test && npm run build
```

Sem `FINSIGHT_TEST_DATABASE_URL`, os testes de integração usam o Postgres embutido; no CI, usam o serviço `pgvector/pgvector:pg17`.

## Avaliação

```bash
cd backend
uv run python -m app.evaluation.runner --embedding fastembed --llm mock --report-dir ../docs/evaluation/reports
```

Detalhes em [evaluation.md](evaluation.md).
