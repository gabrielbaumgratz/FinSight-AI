# FinSight AI — Arquitetura do Sistema

> Status: **implementado**, exceto o que está marcado como *(planejado)*.

## 1. Objetivos e não objetivos

**Objetivos**

- Responder perguntas em linguagem natural sobre os documentos financeiros de uma organização, com respostas **fundamentadas, citadas e verificáveis**.
- Tornar a qualidade do retrieval e da geração **mensurável** (avaliação offline com métricas de retrieval e de geração).
- Aplicar o **isolamento por organização dentro da própria consulta de retrieval**, e não apenas na UI ou na camada da API.
- Rodar totalmente em local com modelos abertos **reais** (sem exigir chave de API) e trocar para providers hospedados por configuração.

**Não objetivos**

- Acompanhamento de carteira, dados de mercado, trading ou recomendação de investimento.
- Um chatbot genérico. Toda resposta passa pelo retrieval; o LLM nunca responde com o próprio conhecimento.
- Operação SaaS multirregião / multi-tenant (cobrança, SSO, SCIM). Documentado como trabalho futuro.

## 2. Visão geral dos componentes

```mermaid
flowchart LR
    subgraph Client
        UI["React SPA<br/>Vite + TS + Tailwind + shadcn/ui"]
    end

    subgraph API["FastAPI service"]
        R["Routers /api/v1"]
        S["Camada de serviços"]
        RAG["Motor RAG<br/>retrieval · rerank · contexto · geração"]
        REPO["Repositórios<br/>SQLAlchemy 2.x"]
    end

    subgraph Workers["Celery workers"]
        ING["Pipeline de ingestão<br/>extração · chunking · embedding · indexação"]
        FIN["Extração financeira"]
        EVAL["Execuções de avaliação"]
    end

    PG[("PostgreSQL 17<br/>+ pgvector<br/>+ busca full-text")]
    RD[("Redis<br/>broker · cache · rate limits")]
    FS[("Armazenamento de arquivos<br/>volume local / compatível com S3")]
    LLM["Providers de LLM<br/>Anthropic · OpenAI · Ollama · mock"]
    EMB["Providers de embedding<br/>FastEmbed local · OpenAI · Voyage · mock"]
    OTEL["Coletor OpenTelemetry<br/>(opcional)"]

    UI -- "HTTPS JSON + SSE" --> R
    R --> S --> REPO --> PG
    S --> RAG
    RAG --> REPO
    RAG --> LLM
    RAG --> EMB
    RAG <--> RD
    S -- "enfileira" --> RD
    RD -- "tarefas" --> Workers
    ING --> FS
    ING --> EMB
    ING --> PG
    FIN --> PG
    EVAL --> RAG
    S --> FS
    API -.-> OTEL
    Workers -.-> OTEL
```

| Componente | Responsabilidade | Por que esta escolha |
|---|---|---|
| React SPA | Biblioteca, workspace de pesquisa, visualizador, comparação, configurações | Stack exigida; o TanStack Query cuida do estado do servidor e do cache. |
| FastAPI | API HTTP, autenticação, validação, streaming SSE | I/O assíncrono para streaming do LLM; contratos Pydantic v2; OpenAPI sem esforço extra. |
| Motor RAG | Processamento da consulta, retrieval híbrido, reranking, montagem do contexto, geração fundamentada, validação de citações | Pacote Python puro em `app/rag`, independente de HTTP, o que permite avaliá-lo offline. |
| Celery workers | Ingestão longa, extração financeira, avaliação | PDFs grandes nunca podem bloquear uma requisição; retries e idempotência vêm embutidos. |
| PostgreSQL + pgvector | Dados relacionais, vetores, índice full-text e filtros de metadados em um único armazenamento transacional | Uma consulta combina similaridade vetorial, FTS e filtros de controle de acesso. Veja o [ADR-0001](decisions/0001-postgres-pgvector-single-store.md). |
| Redis | Broker/result backend do Celery, cache de retrieval, contadores de rate limit | Já é exigido pelo Celery; evita mais uma peça em movimento. |
| Armazenamento de arquivos | Uploads originais, endereçados por hash de conteúdo | Volume local em dev; a interface de storage permite S3/MinIO depois. |

## 3. Estrutura de módulos do backend

```
backend/
  app/
    main.py                 # app factory, middleware, routers
    api/v1/                 # routers: auth, organizations, documents, conversations, retrieval,
                            #          metrics, comparisons, evaluation, settings, dashboard, audit
    core/                   # settings (pydantic-settings), security, logging, telemetry, errors, deps
    database/               # engine/session factory, base model, alembic env
    models/                 # SQLAlchemy ORM models
    schemas/                # Pydantic request/response models (API contracts)
    repositories/           # data access; every org-scoped method takes organization_id explicitly
    services/               # use cases: DocumentService, ConversationService, ComparisonService ...
    ingestion/              # validation, extractors (pdf, docx, txt, ocr), tables, metadata, cleaning
    chunking/               # strategies: fixed, overlap, heading-aware, semantic, table-aware; parent-child
    embeddings/             # EmbeddingProvider protocol + implementations + registry
    retrieval/              # vector, full-text, fusion (RRF), filters, query rewriting/expansion, cache
    reranking/              # Reranker protocol: heuristic baseline, cross-encoder (local), Cohere
    generation/             # LLMProvider protocol, prompts, context builder, citation validator, streaming
    rag/                    # orchestration: RAGPipeline wiring the stages above, tracing of each stage
    financial/              # metric extraction, normalization, verification, deterministic calculations
    evaluation/             # datasets, metrics (recall@k, MRR, nDCG, faithfulness...), runners, reports
    workers/                # celery app, tasks, retry policies
    integrations/           # storage backends, external HTTP clients
    utils/
  alembic/
  tests/
    unit/ integration/ api/ rag/ security/ fixtures/
```

**Direção das dependências:** `api → services → (rag | repositories | ingestion ...) → models/database`. As camadas inferiores nunca importam de `api`. Os providers (LLM, embeddings, rerankers, storage) são resolvidos por registries pequenos e injetados via FastAPI `Depends` e pelo bootstrap do worker, de modo que os testes os substituem sem monkey-patching.

## 4. Principais fluxos de requisição

### 4.1 Upload → documento indexado

1. `POST /api/v1/documents` valida o arquivo (extensão, magic bytes, tamanho, limite de páginas), calcula o hash (SHA-256), armazena o arquivo, cria as linhas de `document` + `document_version` + `processing_job` **em uma única transação** e enfileira `process_document_version(version_id)`.
2. A API retorna `202 Accepted` com o id do job. A UI faz polling em `GET /jobs/{id}` (refetch interval do TanStack Query) para mostrar o progresso por etapa.
3. O worker executa o pipeline de ingestão (veja [rag-pipeline.md](rag-pipeline.md#1-ingestão)). Cada etapa confirma seu progresso; reexecuções são idempotentes.

### 4.2 Pergunta → resposta fundamentada e citada

1. `POST /api/v1/conversations/{id}/messages` (SSE). O serviço carrega o escopo da conversa (documentos, filtros) e os últimos N turnos.
2. Pipeline RAG: condensa a pergunta com o histórico → reescreve/expande → retrieval híbrido (filtro de organização dentro do SQL) → RRF → rerank → expansão para o parent → montagem do contexto → stream da geração.
3. No fim do stream, o **validador de citações** confere cada marcador `[S#]` contra as fontes que de fato estavam no prompt, persiste a mensagem, as citações e o trace de retrieval, e então emite um evento final `done` com as citações validadas.

### 4.3 Arquitetura de processamento assíncrono

```mermaid
sequenceDiagram
    autonumber
    participant UI as React UI
    participant API as FastAPI
    participant PG as PostgreSQL
    participant RQ as Redis (broker)
    participant W as Celery worker
    participant ST as Armazenamento de arquivos

    UI->>API: POST /documents (multipart)
    API->>API: valida tipo, magic bytes, tamanho
    API->>ST: armazena o original (endereçado por conteúdo)
    API->>PG: INSERT document, version, job(status=queued)
    API->>RQ: enfileira process_document_version(version_id)
    API-->>UI: 202 {document_id, job_id}
    RQ->>W: entrega a tarefa (acks_late)
    W->>PG: bloqueia a linha do job (SELECT ... FOR UPDATE SKIP LOCKED)
    loop cada etapa: extract, chunk, embed, index, extract_metrics
        W->>PG: atualiza job.stage, progress
    end
    W->>PG: version.status = ready, incrementa corpus_version da org
    UI->>API: GET /jobs/{id} (polling)
    API-->>UI: {status: succeeded, stage: done}
    Note over W,PG: Falha transitória → retry com backoff exponencial (máx. 3).<br/>Falha permanente → status=failed, error_code armazenado, o usuário pode fazer POST /reprocess.
```

## 5. Preocupações transversais

| Preocupação | Abordagem |
|---|---|
| Autenticação | E-mail + senha (hash Argon2id). Access token JWT de curta duração (15 min) mantido em memória no cliente; refresh token rotativo em um cookie `HttpOnly; Secure; SameSite=Strict`, armazenado com hash no servidor. |
| Autorização | Papéis de membro por organização: `owner`, `admin`, `analyst`, `viewer`. A organização ativa é enviada em `X-Organization-ID`; uma dependência verifica a associação em toda requisição e produz um `OrgContext`. Os repositórios exigem `organization_id` como argumento explícito. O SQL de retrieval sempre filtra por `organization_id = :org_id`. |
| Validação | Schemas Pydantic v2 em todas as fronteiras; enums estritos para tipo de documento, período e tipo de métrica. |
| Erros | Exceções de domínio mapeadas de forma centralizada para respostas RFC 9457 `application/problem+json`; nenhum stack trace vaza. |
| Rate limiting | Contadores de janela fixa no Redis por usuário e por IP; limites mais rígidos em `/auth/*`, uploads e geração de mensagens. |
| Logging | Logs JSON do `structlog` com `request_id`, `org_id`, `user_id`, `job_id`. O texto dos documentos e os segredos nunca são registrados. |
| Tracing | OpenTelemetry para FastAPI, SQLAlchemy, Celery, HTTPX; spans customizados por etapa do RAG (`rag.retrieve.vector`, `rag.rerank`, ...). A exportação OTLP é opcional (perfil Jaeger no Compose). |
| Auditoria | Linha em `audit_logs` para login, upload, exclusão, reprocessamento, alteração de configurações, execução de avaliação e download de documento. |
| Segredos | As chaves de API dos providers vêm do ambiente do servidor ou são salvas pela interface, cifradas (Fernet) em `org_credentials`. O frontend recebe só `configured`/`key_saved` e os 4 últimos caracteres; a chave inteira exige a senha da conta. Veja os [ADR-0008](decisions/0008-provider-secrets-env-only.md) e [ADR-0011](decisions/0011-encrypted-provider-credentials.md). |
| Conteúdo não confiável | O texto dos documentos é dado. Ele é envolvido em blocos de fonte delimitados, nunca concatenado às instruções do sistema; a ingestão sinaliza trechos com aparência de instrução. Veja [security.md](security.md). |

## 6. Topologia de deploy (Docker Compose)

| Serviço | Imagem | Observações |
|---|---|---|
| `postgres` | `pgvector/pgvector:pg17` | Com volume; a extensão `vector` é criada pela primeira migração. |
| `redis` | `redis:7-alpine` | Broker, cache, rate limits. |
| `api` | `backend/Dockerfile` (target `api`) | Executa `alembic upgrade head` na inicialização e depois o Uvicorn. |
| `worker` | mesma imagem (target `worker`) | Worker Celery com Tesseract instalado para OCR. |
| `frontend` | `frontend/Dockerfile` | Build do Vite servido pelo Nginx; `/api` repassado via proxy para `api`. |
| `jaeger` | perfil opcional `observability` | Receptor OTLP + UI. |

## 7. Documentos relacionados

- [Design do pipeline RAG](rag-pipeline.md)
- [Schema do banco de dados](database-schema.md)
- [Contratos da API](api-contracts.md)
- [Roadmap e riscos](roadmap.md)
- [Registros de decisão de arquitetura](decisions/)
