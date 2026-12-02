# Documentação do FinSight AI

| Documento | Status |
|---|---|
| [Arquitetura](architecture.md) — componentes, estrutura de módulos, fluxos, processamento assíncrono | Implementado |
| [Pipeline RAG](rag-pipeline.md) — ingestão, chunking, embeddings, retrieval híbrido, reranking, contexto, geração | Implementado |
| [Schema do banco de dados](database-schema.md) — ERD, tabelas, índices vetoriais e de busca full-text | Implementado |
| [Contratos da API](api-contracts.md) — endpoints v1, eventos SSE, formato de erro | Implementado |
| [Roadmap e riscos](roadmap.md) | Documento vivo |
| [Registros de decisão de arquitetura](decisions/README.md) | 10 aceitos |

## Guias

| Guia | Assunto |
|---|---|
| [Primeiros passos](getting-started.md) | Rodar com Docker ou sem Docker, dados de demonstração, testes |
| [Fundamentos de RAG](rag-fundamentals.md) | O que é RAG, por que usar em finanças, onde falha |
| [Ingestão de documentos](document-ingestion.md) | Extração, limpeza, metadados, idempotência |
| [Embeddings](embeddings-explained.md) | Vetores, similaridade, contextual retrieval, múltiplos modelos |
| [Busca vetorial](vector-search.md) | HNSW, pgvector, filtros |
| [Busca híbrida](hybrid-search.md) | Full-text, expansão, Reciprocal Rank Fusion, cache |
| [Reranking](reranking.md) | Cross-encoder local, heurístico, fallback |
| [Montagem do contexto](context-construction.md) | Dedup, pai-filho, orçamento de tokens |
| [Geração da resposta](answer-generation.md) | Prompt, validação de citações, SSE, provedores |
| [Dados financeiros](financial-data-extraction.md) | Extração, normalização com Decimal, comparações |
| [Avaliação](evaluation.md) | Métricas, dataset, resultados medidos |
| [Segurança](security.md) | Isolamento, autenticação, upload, prompt injection, OWASP |
| [Deploy](deployment.md) | Imagens, Compose, checklist de produção, CI |
| [Demonstração](demo/) | Roteiro do vídeo, storyboard, dados e gravação |

## Índice de diagramas

| # | Diagrama | Localização |
|---|---|---|
| 1 | Arquitetura geral do sistema | [architecture.md §2](architecture.md#2-visão-geral-dos-componentes) |
| 2 | Pipeline de ingestão de documentos | [rag-pipeline.md §1](rag-pipeline.md#1-ingestão) |
| 3 | Pipeline de geração de embeddings | [rag-pipeline.md §4](rag-pipeline.md#4-embeddings) |
| 4 | Pipeline de retrieval híbrido | [rag-pipeline.md §5](rag-pipeline.md#5-retrieval-híbrido) |
| 5 | Reranking e construção do contexto | [rag-pipeline.md §7](rag-pipeline.md#7-construção-do-contexto) |
| 6 | Geração de respostas pelo LLM | [rag-pipeline.md §8](rag-pipeline.md#8-geração-fundamentada) |
| 7 | Relacionamentos do banco de dados | [database-schema.md](database-schema.md#relacionamentos-entre-entidades) |
| 8 | Arquitetura de processamento assíncrono | [architecture.md §4.3](architecture.md#43-arquitetura-de-processamento-assíncrono) |
