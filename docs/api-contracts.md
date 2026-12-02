# FinSight AI — Contratos da API (v1)

> Status: **implementado**. O schema OpenAPI de referência é gerado pelo FastAPI em `/api/v1/openapi.json` (UI em `/api/v1/docs`); este arquivo explica as convenções.

## Convenções

- Caminho base `/api/v1`. Corpos em JSON, campos em `snake_case`, timestamps ISO 8601, ids UUID.
- Autenticação: `Authorization: Bearer <access_token>`. Refresh token em um cookie `HttpOnly` com escopo em `/api/v1/auth`.
- Tenant: `X-Organization-ID: <uuid>` em toda rota com escopo de organização; a associação é verificada no servidor. A organização **nunca** vem do corpo da requisição.
- Paginação: baseada em cursor, `?limit=25&cursor=<opaque>` → `{ "items": [...], "next_cursor": "..." | null }`.
- Erros: problem details da RFC 9457:

```json
{ "type": "https://finsight.dev/errors/document-not-found", "title": "Document not found",
  "status": 404, "detail": "No document with this id in the active organization.", "request_id": "..." }
```

  O acesso entre organizações retorna **404**, e não 403, para que os ids de outros tenants não possam ser sondados.
- Rate limits: `429` com `Retry-After`.

## Endpoints

### Autenticação e organizações

| Método | Caminho | Papel | Descrição |
|---|---|---|---|
| POST | `/auth/register` | público | Cria o usuário + a organização pessoal (owner). |
| POST | `/auth/login` | público | Retorna o access token e define o cookie de refresh. |
| POST | `/auth/refresh` | cookie | Rotaciona o refresh token e retorna um novo access token. |
| POST | `/auth/logout` | usuário | Revoga a família do refresh token. |
| GET | `/auth/me` | usuário | Perfil do usuário + associações. |
| GET / POST | `/organizations` | usuário | Lista as minhas / cria. |
| GET / POST | `/organizations/{id}/members` | admin | Lista / adiciona membro por e-mail com um papel. |
| PATCH / DELETE | `/organizations/{id}/members/{user_id}` | admin | Altera o papel / remove. |

### Documentos e processamento

| Método | Caminho | Papel | Descrição |
|---|---|---|---|
| POST | `/documents` | analyst | Multipart: `file`, opcionais `title`, `company_name`, `document_type`, `fiscal_year`, `fiscal_period`, `currency`. → `202 {document, job}`. Conteúdo duplicado na org → `409` com o id do documento existente. |
| GET | `/documents` | viewer | Filtros: `q`, `company_id`, `document_type`, `fiscal_year`, `fiscal_period`, `status`; paginação por cursor. |
| GET | `/documents/{id}` | viewer | Metadados, versão atual, contagem de páginas, status de processamento, contagem de métricas. |
| PATCH | `/documents/{id}` | analyst | Edita os metadados (incrementa `corpus_version`). |
| DELETE | `/documents/{id}` | admin | Soft delete; os chunks saem do retrieval imediatamente. |
| GET | `/documents/{id}/file` | viewer | Transmite o arquivo original (`Content-Disposition: inline`). Auditado. |
| GET | `/documents/{id}/pages?from=&to=` | viewer | Texto extraído por página (flag de OCR). |
| GET | `/documents/{id}/chunks` | viewer | Chunks com página, seção, tipo; paginado. |
| POST | `/documents/{id}/reprocess` | analyst | Reexecuta a ingestão da versão atual (idempotente). |
| POST | `/documents/{id}/versions` | analyst | Envia uma nova versão do mesmo documento. |
| GET | `/jobs/{id}` | viewer | `{status, stage, progress, attempts, error_code, error_message}` |

### Retrieval e pesquisa

| Método | Caminho | Papel | Descrição |
|---|---|---|---|
| POST | `/retrieval/search` | viewer | Somente retrieval, sem LLM. Corpo: `query`, `filters`, overrides de configuração opcionais. Retorna chunks ranqueados com scores por etapa (`vector_rank`, `fts_rank`, `rrf_score`, `rerank_score`). Alimenta o "inspecionar retrieval" na UI e a demo. |
| GET / POST | `/conversations` | viewer | Lista / cria (`title`, `scope`). |
| GET / PATCH / DELETE | `/conversations/{id}` | dono da conversa | Inclui as mensagens com citações. |
| POST | `/conversations/{id}/messages` | viewer | `text/event-stream`. Corpo: `{ "content": "...", "scope_override": {...}? }`. |
| GET | `/messages/{id}/trace` | viewer | Trace completo de retrieval de uma mensagem do assistente. |
| GET | `/suggested-questions?document_ids=` | viewer | Sugestões determinísticas a partir do tipo de documento e das métricas extraídas. |

**Stream de eventos SSE** de `POST /conversations/{id}/messages`:

```
event: meta
data: {"message_id":"...","retrieval":{"candidates":30,"sources":7,"fallbacks":[]},"provider":{"llm":"anthropic/claude-sonnet-5-5","is_mock":false}}

event: token
data: {"text":"Revenue declined 8.2% [S2] "}

event: citations
data: {"citations":[{"marker":"S2","document_id":"...","document_title":"Acme Annual Report 2024","page_number":34,"excerpt":"...","verified":true}],"invalid_markers":[],"unverified_figures":[]}

event: done
data: {"grounding_status":"grounded","latency_ms":4210}
```

Se nenhuma evidência passar do limiar de relevância, o stream emite `meta` e depois `done` com `grounding_status: "insufficient_evidence"` e uma mensagem fixa, sem LLM.

### Dados financeiros e comparações

| Método | Caminho | Papel | Descrição |
|---|---|---|---|
| GET | `/metrics` | viewer | Filtros: `document_id`, `company_id`, `metric_type`, `fiscal_year`, `verification_status`. Cada item inclui página de origem, id do chunk e confiança. |
| PATCH | `/metrics/{id}` | analyst | Marca como `user_verified` / `rejected`, ou corrige com uma justificativa (auditado). |
| POST | `/comparisons` | viewer | Corpo: `document_ids` ou `{company_ids, periods}`, `metric_types`. Retorna uma tabela determinística (valores, variação absoluta/% calculada em Python com `Decimal`, flags de compatibilidade de moeda/escala, células ausentes explícitas) + referências de fonte. *(Planejado: `narrative: true` para um resumo do LLM restrito à tabela; ainda não implementado.)* |

### Avaliação, configurações, dashboard, auditoria

| Método | Caminho | Papel | Descrição |
|---|---|---|---|
| GET | `/evaluation/runs` / `/evaluation/runs/{id}` | viewer | Resumo das métricas e resultados por pergunta. |
| POST | `/evaluation/runs` | admin | Inicia uma execução (dataset, configuração); job assíncrono. |
| GET | `/settings/providers` | viewer | Providers/modelos disponíveis e se cada um está configurado (`configured: bool`, nunca as chaves). |
| GET / PUT | `/settings/ai` | admin (PUT) | Provider/modelo de LLM da org, modelo de embedding, reranker, parâmetros de retrieval. |
| GET / PUT | `/users/me/preferences` | usuário | Tema, organização padrão. |
| GET | `/dashboard/summary` | viewer | Contagem de documentos por status, documentos recentes, conversas recentes, atividade recente. |
| GET | `/audit-logs` | admin | Trilha de auditoria paginada. |
| GET | `/healthz`, `/readyz` | público | Liveness; o readiness verifica banco, Redis e storage. |
