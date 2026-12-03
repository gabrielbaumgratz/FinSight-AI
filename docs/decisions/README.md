# Registros de Decisão de Arquitetura

| ADR | Decisão |
|---|---|
| [0001](0001-postgres-pgvector-single-store.md) | PostgreSQL + pgvector como único armazenamento de retrieval |
| [0002](0002-multi-model-embedding-storage.md) | Embeddings indexados por modelo, com índices HNSW parciais |
| [0003](0003-rrf-fusion.md) | Reciprocal Rank Fusion para a busca híbrida |
| [0004](0004-baseline-and-local-rerankers.md) | Reranker baseline determinístico mais cross-encoder local |
| [0005](0005-history-is-not-evidence.md) | O histórico da conversa nunca é evidência |
| [0006](0006-provider-abstraction-and-mock-policy.md) | Abstração de providers e política explícita de mocks |
| [0007](0007-deterministic-financial-calculations.md) | Valores financeiros são extraídos e calculados de forma determinística |
| [0008](0008-provider-secrets-env-only.md) | As chaves de API dos providers ficam apenas no ambiente do servidor (parcialmente substituído pelo 0011) |
| [0011](0011-encrypted-provider-credentials.md) | Chaves de API salvas pela interface, cifradas no banco, reveladas só com a senha |
| [0009](0009-celery-idempotent-ingestion.md) | Celery com ingestão idempotente e rastreada por etapa |
| [0010](0010-extractors-pymupdf-first.md) | PyMuPDF e python-docx primeiro, Unstructured opcional |
