# FinSight AI — Schema do Banco de Dados

> Status: **implementado**. A fonte de verdade é a migração do Alembic em `backend/alembic/versions/`; este documento explica a intenção.

PostgreSQL 17 (16 no modo local sem Docker) com a extensão `vector` (pgvector; 0.8+ na imagem Docker). A versão inicial do design previa `citext` e `pg_trgm`; foram retiradas para o schema rodar também no Postgres embutido usado em desenvolvimento: o e-mail é gravado em minúsculas pelo serviço e a busca por título usa `ILIKE`. Todas as chaves primárias são UUIDv7 geradas em Python (ordenadas no tempo, amigáveis a índices). Todos os timestamps são `timestamptz`.

## Relacionamentos entre entidades

```mermaid
erDiagram
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : has
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : has
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--|| USER_PREFERENCES : has
    ORGANIZATIONS ||--|| ORG_AI_SETTINGS : configures
    ORGANIZATIONS ||--o{ COMPANIES : tracks
    ORGANIZATIONS ||--o{ DOCUMENTS : owns
    COMPANIES ||--o{ DOCUMENTS : "reported in"
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : has
    DOCUMENT_VERSIONS ||--o{ DOCUMENT_PAGES : contains
    DOCUMENT_VERSIONS ||--o{ DOCUMENT_CHUNKS : "split into"
    DOCUMENT_CHUNKS ||--o{ DOCUMENT_CHUNKS : "parent of"
    DOCUMENT_CHUNKS ||--o{ CHUNK_EMBEDDINGS : "embedded as"
    EMBEDDING_MODELS ||--o{ CHUNK_EMBEDDINGS : produces
    DOCUMENT_VERSIONS ||--o{ PROCESSING_JOBS : "processed by"
    DOCUMENT_VERSIONS ||--o{ FINANCIAL_METRICS : yields
    DOCUMENT_CHUNKS ||--o{ FINANCIAL_METRICS : "source of"
    ORGANIZATIONS ||--o{ CONVERSATIONS : owns
    USERS ||--o{ CONVERSATIONS : starts
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ CITATIONS : cites
    DOCUMENT_CHUNKS ||--o{ CITATIONS : "cited by"
    EVALUATION_RUNS ||--o{ EVALUATION_RESULTS : contains
    ORGANIZATIONS ||--o{ AUDIT_LOGS : records

    DOCUMENTS {
        uuid id PK
        uuid organization_id FK
        uuid company_id FK
        text title
        enum document_type
        int fiscal_year
        enum fiscal_period
        date period_end_date
        char3 currency
        uuid current_version_id FK
        timestamptz deleted_at
    }
    DOCUMENT_CHUNKS {
        uuid id PK
        uuid organization_id
        uuid document_id
        uuid version_id FK
        uuid parent_id FK
        enum level
        int chunk_index
        text content
        text contextualized_content
        int page_start
        int page_end
        text_array section_path
        enum chunk_type
        tsvector search_vector
        jsonb metadata
    }
    CHUNK_EMBEDDINGS {
        uuid chunk_id PK
        uuid embedding_model_id PK
        uuid organization_id
        vector embedding
    }
    FINANCIAL_METRICS {
        uuid id PK
        uuid version_id FK
        uuid chunk_id FK
        enum metric_type
        text value_raw
        numeric value
        char3 currency
        enum scale
        int fiscal_year
        enum fiscal_period
        enum consolidation
        int page_number
        numeric confidence
        enum verification_status
    }
    CITATIONS {
        uuid id PK
        uuid message_id FK
        uuid chunk_id FK
        text marker
        int page_number
        text excerpt
        bool verified
    }
```

## Tabelas

### Identidade e tenancy

| Tabela | Colunas principais | Restrições / índices |
|---|---|---|
| `users` | `email` (minúsculas), `password_hash`, `full_name`, `is_active`, `last_login_at` | `UNIQUE(email)` |
| `organizations` | `name`, `slug`, `corpus_version bigint` | `UNIQUE(slug)`. `corpus_version` é incrementado a cada alteração de documento e compõe a chave do cache de retrieval. |
| `organization_memberships` | `organization_id`, `user_id`, `role` (`owner/admin/analyst/viewer`) | `UNIQUE(organization_id, user_id)`, índice em `user_id` |
| `refresh_tokens` | `user_id`, `token_hash`, `family_id`, `expires_at`, `revoked_at` | Índice em `token_hash`. O reuso de um token já rotacionado revoga a família inteira. |
| `user_preferences` | `user_id` PK, `theme`, `default_organization_id`, `preferences jsonb` | |
| `org_ai_settings` | `organization_id` PK, `llm_provider`, `llm_model`, `embedding_model_id`, `reranker`, `rag_config jsonb`, `updated_by` | Sem segredos. O `rag_config` é validado pelo modelo Pydantic `RAGConfig` antes de ser salvo. |

### Documentos

| Tabela | Colunas principais | Restrições / índices |
|---|---|---|
| `companies` | `organization_id`, `name`, `ticker`, `country` | `UNIQUE(organization_id, lower(name))` |
| `documents` | veja o ERD; `created_by`, `status` (espelha a versão atual), `deleted_at` (soft delete) | `(organization_id, created_at DESC)`, `(organization_id, company_id, fiscal_year)`, `(organization_id, document_type)`, GIN trigram em `title` para a busca na biblioteca |
| `document_versions` | `document_id`, `organization_id`, `version_number`, `original_filename`, `mime_type`, `size_bytes`, `sha256`, `storage_key`, `page_count`, `extracted_metadata jsonb`, `pipeline_version`, `status` (`queued/processing/ready/failed`), `error_code`, `error_message`, `processed_at` | `UNIQUE(document_id, version_number)`, `UNIQUE(organization_id, sha256)` (detecção de upload duplicado por org) |
| `document_pages` | `version_id`, `page_number`, `page_label`, `text`, `ocr_used`, `char_count` | `UNIQUE(version_id, page_number)`. Alimenta o "inspecionar conteúdo extraído" e a busca de trechos para destaque. |
| `processing_jobs` | `organization_id`, `version_id`, `job_type` (`ingest/reembed/extract_metrics`), `status`, `stage`, `progress`, `attempts`, `celery_task_id`, `idempotency_key`, `error_code`, `error_message`, `started_at`, `finished_at` | `UNIQUE(idempotency_key)`, `(organization_id, status)` |

### Retrieval

| Tabela | Colunas principais | Restrições / índices |
|---|---|---|
| `document_chunks` | veja o ERD; `token_count`, `content_hash`, `organization_id` e `document_id` desnormalizados | `GIN(search_vector)`; `(organization_id, document_id)`; `(parent_id)`; `UNIQUE(version_id, level, chunk_index)` |
| `embedding_models` | `provider`, `model_name`, `model_version`, `dimensions`, `is_active` | `UNIQUE(provider, model_name, model_version)` |
| `chunk_embeddings` | `chunk_id`, `embedding_model_id`, `organization_id`, `document_id`, `embedding vector` (sem dimensão fixa no nível da coluna) | PK `(chunk_id, embedding_model_id)`; **um índice de expressão HNSW parcial por modelo**, criado pelo código que registra o modelo: |

```sql
CREATE INDEX CONCURRENTLY ix_emb_hnsw_<model_short_id>
  ON chunk_embeddings
  USING hnsw ((embedding::vector(384)) vector_cosine_ops)
  WITH (m = 16, ef_construction = 64)
  WHERE embedding_model_id = '<uuid>';
```

As consultas fazem o mesmo cast (`embedding::vector(384) <=> :q`) e incluem o mesmo `WHERE embedding_model_id = ...` para que o planner use esse índice. Isso permite que vários modelos de embedding (e dimensões) coexistam durante migrações e avaliação A/B. Veja o [ADR-0002](decisions/0002-multi-model-embedding-storage.md).

**Coluna de busca full-text:**

```sql
search_vector tsvector GENERATED ALWAYS AS (
  setweight(to_tsvector('english', coalesce(section_title, '')), 'A') ||
  setweight(to_tsvector('english', contextualized_content), 'B')
) STORED
```

### Conversas e evidências

| Tabela | Colunas principais | Observações |
|---|---|---|
| `conversations` | `organization_id`, `user_id`, `title`, `scope jsonb` (ids de documentos, filtros), `archived_at` | Índice `(organization_id, user_id, updated_at DESC)` |
| `messages` | `conversation_id`, `role`, `content`, `status` (`streaming/complete/failed`), `grounding_status`, `llm_provider`, `llm_model`, `is_mock bool`, `retrieval_trace jsonb`, `prompt_tokens`, `completion_tokens`, `latency_ms` | O `retrieval_trace` guarda as consultas reescritas, os ids dos candidatos com ranks/scores por etapa, a configuração resolvida e os fallbacks. |
| `citations` | `message_id`, `chunk_id`, `document_id`, `marker`, `page_number`, `excerpt`, `rerank_score`, `verified`, `unverified_figures jsonb` | O `ON DELETE` de um documento mantém a linha da citação com `chunk_id` nulo e o trecho armazenado, para que respostas antigas continuem auditáveis. |

### Dados financeiros

| Tabela | Colunas principais | Observações |
|---|---|---|
| `financial_metrics` | veja o ERD; além de `organization_id`, `document_id`, `company_id`, `label_raw`, `unit`, `period_label`, `period_end`, `extraction_method` (`table/pattern/llm`), `verified_by`, `verified_at` | `value numeric(28,6)`; índices `(organization_id, company_id, metric_type, fiscal_year)`, `(version_id)` |

### Avaliação e auditoria

| Tabela | Colunas principais |
|---|---|
| `evaluation_runs` | `dataset_name`, `dataset_version`, `rag_config jsonb`, `providers jsonb`, `summary_metrics jsonb`, `status`, `started_at`, `finished_at` |
| `evaluation_results` | `run_id`, `question_id`, `retrieved jsonb`, `answer`, `metrics jsonb` |
| `audit_logs` | `organization_id`, `user_id`, `action`, `resource_type`, `resource_id`, `ip`, `user_agent`, `details jsonb`, `created_at` — somente inserção (append-only); índice `(organization_id, created_at DESC)` |

## Notas de normalização

- O `organization_id` é **desnormalizado** de propósito em chunks, embeddings, versões e métricas. Ele duplica um dado derivável por joins, mas faz do filtro de tenant um único predicado indexado, no ponto exato em que o retrieval acontece. O pipeline de ingestão grava o valor a partir do documento pai; não há trigger no banco (mudança de organização de um documento não é suportada).
- Todos os enums são `VARCHAR` + `CHECK` (SQLAlchemy `Enum(native_enum=False)`), para evoluir sem `ALTER TYPE`.
