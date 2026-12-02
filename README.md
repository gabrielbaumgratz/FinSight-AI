# FinSight AI

**Pesquisa em documentos financeiros com respostas ancoradas em evidência.** Envie relatórios anuais, trimestrais e apresentações de resultados; pergunte em linguagem natural; receba respostas em que cada afirmação aponta para o documento, a página e o trecho de onde veio — ou um "os documentos não contêm evidência suficiente".

[English version](README.en.md) · [Documentação](docs/README.md) · [Primeiros passos](docs/getting-started.md) · [Avaliação](docs/evaluation.md)

![Pesquisa com citações e trilha de evidência](docs/assets/screenshots/06-question-and-answer.png)

> **Sobre os dados das imagens:** todas as empresas e números mostrados (Northwind Analytics, Solace Renewables, Meridian Foods) são **fictícios**, gerados para o corpus de avaliação. As respostas das capturas vêm do **provedor mock** (marcado como "Mock provider" na interface), porque esta instalação não tinha chave de LLM. Embeddings, busca e reranking são modelos reais rodando localmente.

## O problema

Analistas passam horas procurando números e justificativas em PDFs longos. Um chatbot genérico responde rápido, mas inventa números e não diz de onde tirou. Em finanças, resposta sem fonte não serve: alguém precisa abrir a página e conferir.

O FinSight resolve com **RAG (Retrieval-Augmented Generation)**: antes de qualquer resposta, ele busca os trechos relevantes nos documentos da organização, entrega só esses trechos ao modelo com regras estritas, e o **backend** confere cada citação e cada número antes de mostrar a resposta.

## Funcionalidades

| Área | O que faz |
|---|---|
| Ingestão | PDF, DOCX e TXT; validação por assinatura binária; preservação de página; títulos por tipografia; tabelas em Markdown com legenda; OCR (Tesseract); metadados inferidos (empresa, tipo, ano, trimestre, moeda); processamento assíncrono com Celery, idempotente e com retry |
| Chunking | 4 estratégias (fixa, com sobreposição, por título, semântica) + tabelas isoladas + hierarquia pai/filho, configuráveis e testadas |
| Embeddings | FastEmbed local (padrão, sem chave), OpenAI, Voyage e mock; um vetor por modelo com índice HNSW parcial por modelo |
| Busca | Híbrida (pgvector + full-text do PostgreSQL) com Reciprocal Rank Fusion, expansão com sinônimos financeiros, filtros de período, empresa e documento, **isolamento por organização dentro do SQL**, cache invalidado por versão do corpus |
| Reranking | Cross-encoder local (padrão), heurístico determinístico e Cohere; fallback sempre registrado |
| Resposta | Streaming (SSE), citações `[S#]` **validadas pelo backend**, checagem dos números contra a fonte, status de ancoragem, abstenção quando falta evidência, histórico que nunca vira evidência |
| Dados financeiros | Receita, lucro, EBITDA, dívida, fluxo de caixa e outros extraídos de tabelas e frases, normalizados com `Decimal`, com página, período, moeda, escala e confiança; comparações calculadas em Python |
| Avaliação | Recall@K, Precision@K, MRR, nDCG, faithfulness, correção de citações, relevância, abstenção; 27 perguntas (5 sem resposta); 6 configurações comparadas |
| Interface | React 19 + TypeScript + Tailwind + shadcn/ui; visão geral com checklist de início, biblioteca, workspace de pesquisa, visualizador de PDF com o trecho citado destacado, comparação, avaliação e configurações; **tour guiado em português, inglês e espanhol**; **várias organizações** (um workspace por empresa ou cliente); tema claro e escuro; layout para celular |
| Provedores de IA | Anthropic Claude, OpenAI, **Google Gemini**, Ollama local e qualquer serviço compatível com OpenAI (DeepSeek, Groq, OpenRouter, Mistral…), com nome de modelo livre; as chaves ficam só no servidor e a tela de Configurações mostra o que falta configurar |
| Segurança | Argon2id, JWT curto + refresh rotativo com detecção de reuso, papéis por organização, rate limit, auditoria, defesa contra prompt injection nos documentos, chaves só no servidor |

## Capturas da aplicação real

| | |
|---|---|
| ![Visão geral](docs/assets/screenshots/01-dashboard.png) **Visão geral** | ![Biblioteca](docs/assets/screenshots/02-document-library.png) **Biblioteca de documentos** |
| ![Upload](docs/assets/screenshots/03-document-upload.png) **Upload com metadados opcionais** | ![Processando](docs/assets/screenshots/04-document-processing.png) **Processamento assíncrono** |
| ![Tour guiado](docs/assets/screenshots/17-guided-tour-spotlight.png) **Tour guiado (português, inglês e espanhol)** | ![Organizações](docs/assets/screenshots/18-organization-menu.png) **Várias organizações, uma por empresa ou cliente** |
| ![Citação e trace](docs/assets/screenshots/07-citation-and-retrieval-trace.png) **Citação e trilha de busca (ranks vetorial, textual, RRF e rerank)** | ![Sem resposta](docs/assets/screenshots/08-unanswerable-question.png) **Pergunta sem resposta nos documentos** |
| ![PDF](docs/assets/screenshots/09-pdf-viewer-cited-excerpt.png) **PDF com o trecho citado destacado** | ![Comparação](docs/assets/screenshots/10-financial-comparison.png) **Comparação calculada em Python** |
| ![Avaliação](docs/assets/screenshots/11-evaluation-dashboard.png) **Painel de avaliação** | ![Tema escuro](docs/assets/screenshots/13-research-dark.png) **Tema escuro** |

Mais: [login](docs/assets/screenshots/00-sign-in.png), [workspace vazio](docs/assets/screenshots/05-research-workspace.png), [configurações](docs/assets/screenshots/12-settings.png), [celular](docs/assets/screenshots/14-mobile-overview.png). As capturas são geradas por `frontend/scripts/screenshots.mjs` contra a aplicação rodando.

## Arquitetura

```mermaid
flowchart LR
    UI["React SPA"] -- "JSON + SSE" --> API["FastAPI"]
    API --> RAG["Motor de RAG<br/>busca híbrida · rerank · contexto · geração · validação"]
    API -- "enfileira" --> Q[("Redis")]
    Q --> W["Worker Celery<br/>extração · chunking · embeddings · métricas"]
    RAG --> PG[("PostgreSQL + pgvector<br/>+ full-text")]
    W --> PG
    RAG --> LLM["LLM<br/>Anthropic · OpenAI · Ollama · mock"]
    RAG --> EMB["Embeddings / reranker<br/>locais (FastEmbed)"]
    W --> EMB
```

Diagramas detalhados (ingestão, embeddings, busca híbrida, reranking e contexto, geração, banco, processamento assíncrono) em [docs/README.md](docs/README.md#índice-de-diagramas). Decisões importantes em [docs/decisions](docs/decisions/README.md).

### Como uma pergunta é respondida

1. **Entender a pergunta** — reescreve abreviações (opex, capex), expande com sinônimos financeiros, extrai períodos ("Q2 2025", "fiscal 2024").
2. **Buscar** — busca vetorial (HNSW, cosseno) e full-text (`tsvector`) em paralelo, ambas com `organization_id = :org` dentro do SQL. [Mais](docs/hybrid-search.md)
3. **Fundir** — Reciprocal Rank Fusion: concordância entre as duas buscas sobe o resultado.
4. **Reordenar** — cross-encoder lê pergunta e trecho juntos; abaixo do limiar, o trecho sai. [Mais](docs/reranking.md)
5. **Montar o contexto** — dedup, no máximo 2 trechos por página, seção inteira quando vários pedaços dela foram escolhidos, orçamento de tokens, ordem por período. [Mais](docs/context-construction.md)
6. **Gerar** — o modelo recebe fontes numeradas `<source id="S1">` e regras estritas; o texto chega por streaming.
7. **Validar** — o backend remove marcadores inventados, confere cada número na fonte citada e define o status: ancorada, parcialmente verificada ou sem evidência. [Mais](docs/answer-generation.md)

## Resultados medidos

Avaliação de busca com modelos locais (`bge-small-en-v1.5` + cross-encoder `ms-marco-MiniLM-L-6-v2`), 22 perguntas com resposta:

| Configuração | Recall@1 | Recall@3 | MRR | nDCG@5 |
|---|---|---|---|---|
| Só vetorial | 0,795 | 0,932 | 0,913 | 0,885 |
| Só full-text | 0,727 | 0,886 | 0,864 | 0,865 |
| Híbrida, ordem da RRF | 0,682 | 0,932 | 0,835 | 0,822 |
| Híbrida + cross-encoder (padrão) | 0,773 | 0,977 | 0,909 | 0,884 |

O reranker recupera a perda da fusão e tem o melhor Recall@3; neste corpus pequeno empata com a busca vetorial pura. Análise completa, limitações e números de geração em [docs/evaluation.md](docs/evaluation.md).

## Tecnologias

**Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async + sync), Alembic, PostgreSQL + pgvector, Redis, Celery, PyMuPDF, python-docx, Tesseract, FastEmbed (ONNX), SDK da Anthropic, structlog, OpenTelemetry.
**Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, shadcn/ui, TanStack Query, React Router, Recharts, react-pdf.
**Infra:** Docker, Docker Compose, GitHub Actions, Nginx.

## Rodando

```bash
# com Docker
cp .env.example .env              # defina FINSIGHT_JWT_SECRET; sem chave de LLM use FINSIGHT_DEFAULT_LLM_PROVIDER=mock
docker compose up --build         # http://localhost:8080

# sem Docker (Postgres + pgvector embutido)
cd backend && uv sync && uv run python scripts/run_local.py --worker
cd frontend && npm install && npm run dev          # http://localhost:5173
cd backend && uv run python scripts/seed_demo.py   # usuário demo + 7 relatórios fictícios
```

Passo a passo, variáveis de ambiente e solução de problemas em [docs/getting-started.md](docs/getting-started.md). Documentação da API: `http://localhost:8000/api/v1/docs` (OpenAPI gerado pelo FastAPI) e [docs/api-contracts.md](docs/api-contracts.md).

## Testes

```bash
cd backend && uv run pytest        # 53 testes: unitários, API, segurança, RAG ponta a ponta com Postgres real
cd frontend && npm run test        # Vitest
```

Cobrem, entre outros: isolamento entre organizações na busca, rotação e reuso de refresh token, upload inválido e duplicado, falha da fila, injeção de instruções em documentos, citações inventadas, números que não estão na fonte, perguntas sem resposta, estratégias de chunking e métricas de avaliação.

## Estado do projeto

Funciona de ponta a ponta localmente: ingestão, busca, respostas citadas (com provedor mock), comparações, avaliação e interface. **Ainda não verificado:** `docker compose` e o workflow de CI (escritos, mas esta máquina não tinha Docker e a pasta ainda não está no GitHub), e respostas de um LLM real (exige `FINSIGHT_ANTHROPIC_API_KEY`, OpenAI ou Ollama).

## Próximos passos

- Avaliar a geração com um LLM real e publicar o relatório.
- Contexto escrito por LLM (contextual retrieval) comparado ao cabeçalho determinístico.
- Resumo narrativo nas comparações, restrito à tabela calculada.
- Corpus de avaliação maior, com relatórios públicos reais (SEC EDGAR).
- Row-Level Security no PostgreSQL, storage S3, antivírus no upload.
