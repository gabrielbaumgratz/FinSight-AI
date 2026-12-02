# Busca vetorial

## O que é

Dada a pergunta transformada em vetor, a busca vetorial encontra os chunks cujos vetores estão mais próximos. Fazer isso comparando com **todos** os vetores (busca exata) é simples e correto, mas fica lento com milhões de chunks. Índices de **vizinhos aproximados** (ANN) trocam um pouco de precisão por muita velocidade.

## HNSW em uma página

O FinSight usa o índice **HNSW** (Hierarchical Navigable Small World) do pgvector:

- Os vetores formam um grafo: cada um ligado a cerca de `m = 16` vizinhos próximos.
- Há várias camadas; as de cima têm poucos nós e ligações longas, como uma rodovia; a de baixo tem todos os nós.
- A busca entra pelo topo, desce camada por camada indo sempre para o vizinho mais próximo da pergunta, e na camada de baixo explora `ef_search` candidatos.
- Construção com `ef_construction = 64`: mais alto = grafo melhor e indexação mais lenta.

A distância usada é a de cosseno (operador `<=>`, classe `vector_cosine_ops`).

## Por que PostgreSQL + pgvector

O FinSight precisa, na mesma consulta, de similaridade vetorial, filtro de organização, filtro por documento e período, e exclusão de documentos apagados. Com tudo no PostgreSQL isso é um `WHERE` ao lado do operador de distância, numa transação só ([ADR-0001](decisions/0001-postgres-pgvector-single-store.md)).

## A consulta real

```sql
SELECT c.id, (e.embedding::vector(384) <=> CAST(:qv AS vector(384))) AS distance
FROM chunk_embeddings e
JOIN document_chunks c ON c.id = e.chunk_id
JOIN documents d ON d.id = c.document_id
WHERE e.embedding_model_id = :model_id
  AND e.organization_id = :org_id
  AND c.organization_id = :org_id AND d.organization_id = :org_id
  AND d.deleted_at IS NULL AND d.status = 'ready'
  AND c.version_id = d.current_version_id
  AND c.level = 'child'
ORDER BY e.embedding::vector(384) <=> CAST(:qv AS vector(384))
LIMIT :k
```

A expressão `embedding::vector(384)` e o filtro `embedding_model_id` são idênticos aos do índice parcial criado quando o modelo é registrado:

```sql
CREATE INDEX ix_emb_hnsw_<id> ON chunk_embeddings
USING hnsw ((embedding::vector(384)) vector_cosine_ops)
WITH (m = 16, ef_construction = 64)
WHERE embedding_model_id = '<uuid>';
```

Assim o planejador do PostgreSQL usa o índice certo para cada modelo.

## Filtro + ANN: o cuidado necessário

Um índice HNSW devolve os K mais próximos e só depois o `WHERE` filtra. Com um filtro muito seletivo (um único documento entre milhares) sobram poucos resultados. Mitigações:

- pgvector 0.8+ tem **iterative index scan**, que continua a busca no grafo até preencher o `LIMIT` respeitando o filtro. `vector_search()` liga `hnsw.iterative_scan = relaxed_order` na transação da consulta. A imagem Docker (`pgvector/pgvector:pg17`) traz uma versão com esse recurso.
- O modo local sem Docker usa pgvector 0.6 (pacote `pgserver`), que ignora esse parâmetro. Em volumes pequenos o PostgreSQL costuma nem usar o índice HNSW e faz a busca exata, que é correta.
- Limitação conhecida: em escala, a combinação de filtros muito seletivos com HNSW precisa ser medida (plano de execução e recall) antes de virar padrão.

## Onde está no código

- `app/retrieval/search.py` → `vector_search()` e `_base_where()`
- `app/embeddings/registry.py` → criação idempotente do índice parcial
- `app/rag/pipeline.py` → embedding da pergunta (em thread, pois o modelo é síncrono e usa CPU) e cache de resultados
