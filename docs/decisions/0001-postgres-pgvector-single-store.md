# ADR-0001: PostgreSQL + pgvector como único armazenamento de retrieval

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

O retrieval híbrido precisa de similaridade vetorial, busca full-text, filtros de metadados e isolamento de tenant na mesma consulta. Um banco vetorial dedicado (Qdrant, Weaviate, Pinecone) duplicaria metadados, exigiria consistência entre armazenamentos e afastaria o filtro de controle de acesso da fonte de verdade relacional.

## Decisão

Armazenar chunks, embeddings, o `tsvector` de busca full-text e todos os metadados no PostgreSQL 17 com pgvector (HNSW, cosseno). Os candidatos vetoriais e full-text são recuperados com SQL que sempre inclui `organization_id = :org_id`.

## Consequências

- **Pró:** Um único armazenamento transacional; exclusões e reindexações são atômicas; o filtro de tenant é uma cláusula WHERE ao lado do operador de similaridade.
- **Pró:** Menos serviços para executar, fazer backup e proteger.
- **Contra:** O HNSW com filtros seletivos pode retornar menos linhas que o esperado; mitigado com as iterative scans do pgvector 0.8+; um fallback de busca exata para escopos pequenos fica planejado.
- **Contra:** Com dezenas de milhões de chunks, um motor dedicado pode escalar melhor; o módulo `retrieval` esconde o armazenamento atrás de um repositório, então ele pode ser trocado.
