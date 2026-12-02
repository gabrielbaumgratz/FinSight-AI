# ADR-0002: Embeddings indexados por modelo, com índices HNSW parciais

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

Os índices do pgvector exigem dimensão fixa, mas a plataforma precisa suportar vários providers de embedding, atualizações de modelo e avaliação A/B sem misturar espaços vetoriais.

## Decisão

`chunk_embeddings(chunk_id, embedding_model_id, embedding vector)` com uma coluna `vector` sem dimensão. Registrar um modelo cria um índice parcial de expressão `USING hnsw ((embedding::vector(D)) vector_cosine_ops) WHERE embedding_model_id = <id>`. As consultas fazem o mesmo cast e o mesmo filtro.

## Consequências

- **Pró:** Vários modelos coexistem; a troca é uma mudança de configuração após um re-embedding em background.
- **Pró:** O id e a versão do modelo são registrados para cada vetor (reprodutibilidade).
- **Contra:** O DDL do índice é criado em runtime pelo registro de modelos (protegido, idempotente, `CONCURRENTLY`), e não apenas no Alembic.
