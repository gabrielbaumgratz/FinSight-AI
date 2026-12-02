# Material de portfólio

Textos prontos para GitHub, LinkedIn e entrevistas. Os textos para público internacional estão em inglês. Todos os números vêm de [evaluation.md](evaluation.md) e da suíte de testes; não use números que não estejam lá.

## Descrição curta do repositório (GitHub, ≤ 350 caracteres)

> Evidence-grounded RAG platform for financial reports: hybrid search (pgvector + PostgreSQL full-text, RRF), local cross-encoder reranking, backend-validated citations with page numbers, deterministic financial metric extraction, and a measured evaluation suite. FastAPI · Celery · React · TypeScript.

Tópicos sugeridos: `rag`, `retrieval-augmented-generation`, `pgvector`, `hybrid-search`, `fastapi`, `react`, `llm`, `financial-analysis`, `evaluation`, `postgresql`.

## Descrição para o LinkedIn (inglês)

> **FinSight AI — evidence-grounded research over financial reports**
>
> I built a retrieval-augmented generation (RAG) platform where every answer about a financial report links to the document, page and excerpt it came from — or says the documents do not contain enough evidence.
>
> What I worked on:
> • Document ingestion for PDF, DOCX and TXT with page preservation, typographic heading detection, table extraction, OCR and asynchronous, idempotent processing (Celery).
> • Hybrid retrieval in PostgreSQL: pgvector HNSW + full-text search fused with Reciprocal Rank Fusion, with organization isolation enforced inside the SQL.
> • A local cross-encoder reranker and a context builder with deduplication, parent-child chunks and token budgets.
> • Citation validation in the backend: invented source markers are removed and every number in an answer is checked against the cited source.
> • Deterministic extraction of revenue, net income, EBITDA, debt and more, normalised with Decimal and compared in Python — never by the LLM.
> • An evaluation harness (Recall@K, MRR, nDCG, faithfulness, citation correctness, abstention on unanswerable questions) comparing six retrieval configurations.
>
> Stack: Python, FastAPI, SQLAlchemy, PostgreSQL + pgvector, Redis, Celery, FastEmbed, Anthropic SDK, React, TypeScript, Tailwind, TanStack Query, Docker, GitHub Actions.

## Resumo técnico para recrutadores (inglês, ~120 palavras)

> FinSight AI is a full-stack RAG system for financial documents. A FastAPI backend ingests reports asynchronously, splits them into section-aware chunks, embeds them with a local model and stores vectors, full-text indexes and metadata in a single PostgreSQL database with pgvector. Questions run hybrid search with Reciprocal Rank Fusion and a local cross-encoder reranker; the answer is streamed over SSE and its citations and figures are validated by the backend before they are shown. Financial metrics are extracted deterministically and compared with exact decimal arithmetic. Retrieval quality is measured on a curated question set: the default configuration reaches MRR 0.909 and Recall@3 0.977 on the synthetic corpus. The React/TypeScript frontend includes a PDF viewer that highlights the cited excerpt. 53 backend tests run against a real PostgreSQL.

## Desafios de engenharia resolvidos

| Desafio | Solução |
|---|---|
| Respostas que inventam números | Validador no backend confere cada número da frase citada na fonte, aceitando mudança de escala (bilhões × milhões) |
| Citações inventadas pelo modelo | O modelo só vê marcadores `S1..Sn`; o mapa para chunk, documento e página existe só no servidor; marcadores desconhecidos são removidos |
| Vazamento entre organizações | `organization_id` desnormalizado e filtrado dentro do SQL vetorial e full-text; testes forçam ids de outra organização |
| Vários modelos de embedding sem misturar vetores | Coluna `vector` sem dimensão fixa + índice HNSW parcial por modelo |
| Scores incomparáveis entre buscas | Reciprocal Rank Fusion (por posição), com fusão ponderada como alternativa medida |
| Prompt injection dentro dos PDFs | Fontes delimitadas e escapadas, sinalização na ingestão, modelo sem ferramentas, validação posterior |
| Perguntas sem resposta nos documentos | Limiar de relevância antes da geração, aviso de período ausente, perguntas sem resposta na avaliação |
| Retries sem duplicar dados | Jobs idempotentes que regravam os dados derivados da versão numa transação |
| Metadados errados (anual classificado como trimestral) | Prioridade para título e nome do arquivo sobre o corpo; teste de regressão |
| Desenvolvimento sem Docker no Windows | Postgres + pgvector embutido (`pgserver`) e broker Celery em arquivos para rodar tudo localmente |

Bugs reais encontrados pela própria verificação (todos com teste): índice funcional que usava `lower('name')` literal, `scrollIntoView` retornando Promise no Chrome atual e quebrando a limpeza de efeitos do React, rate limit de login aplicado a `/auth/refresh` (derrubava a sessão ao recarregar), validador que separava o marcador `[S1]` da frase quando vinha depois do ponto, condensação de pergunta que contaminava o período da nova pergunta com o da anterior.

## Métricas que podem ser citadas

| Métrica | Valor | Fonte |
|---|---|---|
| MRR, configuração padrão | 0,909 | [evaluation.md](evaluation.md) |
| Recall@3, configuração padrão | 0,977 | idem |
| Ganho do reranker sobre a fusão sozinha (MRR) | 0,835 → 0,909 | idem |
| Abstenção correta em perguntas sem resposta (provedor mock) | 3 de 5 | idem |
| Testes do backend | 53 (unitários, API, segurança, RAG ponta a ponta) | `uv run pytest` |
| Latência de busca + rerank local (CPU) | ~1,1 s p50 | idem |

Diga sempre que o corpus é sintético e pequeno, e que a geração foi medida com o provedor mock.

## Roteiro de 5 minutos para entrevista técnica

1. **O problema (30 s)** — RAG em finanças só vale se cada número puder ser conferido.
2. **Demo (2 min)** — fazer a pergunta sobre a Northwind, clicar em S1, abrir a página com o trecho destacado, mostrar o retrieval trace, fazer a pergunta de 2019 e mostrar a abstenção.
3. **Decisão de arquitetura (1 min)** — por que tudo no PostgreSQL: o filtro de organização fica no mesmo `WHERE` da similaridade vetorial ([ADR-0001](decisions/0001-postgres-pgvector-single-store.md)).
4. **Medição (1 min)** — mostrar a tela de avaliação: a fusão sozinha piora a ordem, o reranker recupera; por que mantive a busca híbrida mesmo empatando com a vetorial.
5. **O que faria a seguir (30 s)** — avaliar com um LLM real, corpus maior com relatórios públicos, contexto escrito por LLM, RLS no Postgres.

Perguntas prováveis e onde está a resposta: "como evita alucinação?" → [answer-generation.md](answer-generation.md); "como escala?" → [deployment.md](deployment.md#escala); "e se o reranker cair?" → [reranking.md](reranking.md#fallback-explícito); "como garante isolamento?" → [security.md](security.md).
