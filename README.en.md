# FinSight AI

**Evidence-grounded research over financial documents.** Upload annual reports, quarterly filings and earnings decks; ask questions in plain English; get answers where every claim links back to the document, page and excerpt it came from — or an explicit "the documents do not contain sufficient evidence".

[Versão em português](README.md) · [Documentation (Portuguese)](docs/README.md) · [Demo video](docs/demo/finsight-demo.mp4)

![Research workspace with validated citations](docs/assets/screenshots/06-question-and-answer.png)

> **About the data in the screenshots:** every company and figure shown (Northwind Analytics, Solace Renewables, Meridian Foods) is **fictional**, generated for the evaluation corpus. Answers in the screenshots come from the **mock provider** (labelled "Mock provider" in the UI) because this installation had no LLM API key. Embeddings, search and reranking are real models running locally.

## The problem

Analysts spend hours digging figures and explanations out of long PDFs. A generic chatbot answers quickly, but invents numbers and never says where they came from. In finance an answer without a source is useless: someone has to open the page and check.

FinSight is built around **retrieval-augmented generation (RAG)**: before any answer, it retrieves the relevant passages from the organization's own documents, gives only those passages to the model under strict rules, and the **backend** verifies every citation and every figure before the answer is shown.

## Features

| Area | What it does |
|---|---|
| Ingestion | PDF, DOCX, TXT; validation by file signature; page preservation; typographic heading detection; tables as Markdown with captions; OCR (Tesseract); inferred metadata (company, type, year, quarter, currency); asynchronous, idempotent Celery processing with retries |
| Chunking | Four strategies (fixed, overlapping, heading-aware, semantic) + isolated tables + parent/child hierarchy, configurable and tested |
| Embeddings | Local FastEmbed (default, no key), OpenAI, Voyage and a mock; one vector per model with a partial HNSW index per model |
| Retrieval | Hybrid (pgvector + PostgreSQL full-text) with Reciprocal Rank Fusion, financial synonym expansion, period/company/document filters, **organization isolation inside the SQL**, cache invalidated by corpus version |
| Reranking | Local cross-encoder (default), deterministic heuristic, Cohere; every fallback is recorded |
| Answers | SSE streaming, `[S#]` citations **validated by the backend**, figure check against the source, grounding status, abstention when evidence is missing, chat history never used as evidence |
| Financial data | Revenue, income, EBITDA, debt, cash flow and more, extracted from tables and sentences, normalised with `Decimal`, with page, period, currency, scale and confidence; comparisons computed in Python |
| Evaluation | Recall@K, Precision@K, MRR, nDCG, faithfulness, citation correctness, relevance, abstention; 27 questions (5 unanswerable); six configurations compared |
| UI | React 19 + TypeScript + Tailwind + shadcn/ui: overview with a getting-started checklist, library, research workspace, PDF viewer highlighting the cited excerpt, comparison, evaluation, settings; **guided tour in English, Portuguese and Spanish**; **multiple organizations** (one workspace per company or client); light and dark themes; phone layout |
| AI providers | Anthropic Claude, OpenAI, **Google Gemini**, local Ollama and any OpenAI-compatible service (DeepSeek, Groq, OpenRouter, Mistral…), with a free-text model name; keys stay on the server and Settings shows what is missing |
| Security | Argon2id, short JWT + rotating refresh token with reuse detection, per-organization roles, rate limiting, audit log, prompt-injection defences for document content, keys server-side only |

## Screenshots of the running application

| | |
|---|---|
| ![Overview](docs/assets/screenshots/01-dashboard.png) **Overview** | ![Library](docs/assets/screenshots/02-document-library.png) **Document library** |
| ![Upload](docs/assets/screenshots/03-document-upload.png) **Upload with optional metadata** | ![Processing](docs/assets/screenshots/04-document-processing.png) **Asynchronous processing** |
| ![Guided tour](docs/assets/screenshots/17-guided-tour-spotlight.png) **Guided tour (English, Portuguese, Spanish)** | ![Organizations](docs/assets/screenshots/18-organization-menu.png) **Multiple organizations, one per company or client** |
| ![Citation and trace](docs/assets/screenshots/07-citation-and-retrieval-trace.png) **Citation and retrieval trace (vector, text, RRF and rerank ranks)** | ![Unanswerable](docs/assets/screenshots/08-unanswerable-question.png) **Question not covered by the documents** |
| ![PDF](docs/assets/screenshots/09-pdf-viewer-cited-excerpt.png) **PDF with the cited excerpt highlighted** | ![Compare](docs/assets/screenshots/10-financial-comparison.png) **Comparison computed in Python** |
| ![Evaluation](docs/assets/screenshots/11-evaluation-dashboard.png) **Evaluation dashboard** | ![Dark](docs/assets/screenshots/13-research-dark.png) **Dark theme** |

Screenshots are produced by `frontend/scripts/screenshots.mjs` against the running app.

## Architecture

```mermaid
flowchart LR
    UI["React SPA"] -- "JSON + SSE" --> API["FastAPI"]
    API --> RAG["RAG engine<br/>hybrid search · rerank · context · generation · validation"]
    API -- "enqueue" --> Q[("Redis")]
    Q --> W["Celery worker<br/>extraction · chunking · embeddings · metrics"]
    RAG --> PG[("PostgreSQL + pgvector<br/>+ full-text")]
    W --> PG
    RAG --> LLM["LLM<br/>Anthropic · OpenAI · Ollama · mock"]
    RAG --> EMB["Embeddings / reranker<br/>local (FastEmbed)"]
    W --> EMB
```

### How a question is answered

1. **Understand** — expand abbreviations (opex, capex), add financial synonyms, parse periods ("Q2 2025", "fiscal 2024").
2. **Retrieve** — vector search (HNSW, cosine) and full-text search (`tsvector`), both with `organization_id = :org` inside the SQL.
3. **Fuse** — Reciprocal Rank Fusion: agreement between the two searches lifts a result.
4. **Rerank** — a cross-encoder reads question and passage together; passages below the threshold are dropped.
5. **Build context** — deduplication, at most two passages per page, whole section when several of its pieces were picked, token budget, period order.
6. **Generate** — numbered `<source id="S1">` blocks and strict rules; tokens stream to the UI.
7. **Validate** — the backend strips invented markers, checks each figure against the cited source and sets the grounding status.

## Measured results

Retrieval evaluation with local models (`bge-small-en-v1.5` + `ms-marco-MiniLM-L-6-v2` cross-encoder), 22 answerable questions:

| Configuration | Recall@1 | Recall@3 | MRR | nDCG@5 |
|---|---|---|---|---|
| Vector only | 0.795 | 0.932 | 0.913 | 0.885 |
| Full-text only | 0.727 | 0.886 | 0.864 | 0.865 |
| Hybrid, RRF order | 0.682 | 0.932 | 0.835 | 0.822 |
| Hybrid + cross-encoder (default) | 0.773 | 0.977 | 0.909 | 0.884 |

The reranker recovers what fusion alone loses and gives the best Recall@3; on this small synthetic corpus it ties with vector-only search on MRR. Full analysis, run-to-run variation and generation numbers (mock provider) in [docs/evaluation.md](docs/evaluation.md).

## Tech stack

**Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL + pgvector, Redis, Celery, PyMuPDF, python-docx, Tesseract, FastEmbed (ONNX), Anthropic SDK, structlog, OpenTelemetry.
**Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, shadcn/ui, TanStack Query, React Router, Recharts, react-pdf.
**Infra:** Docker, Docker Compose, GitHub Actions, Nginx.

## Running it

```bash
# with Docker
cp .env.example .env              # set FINSIGHT_JWT_SECRET; without an LLM key use FINSIGHT_DEFAULT_LLM_PROVIDER=mock
docker compose up --build         # http://localhost:8080

# without Docker (embedded Postgres + pgvector)
cd backend && uv sync && uv run python scripts/run_local.py --worker
cd frontend && npm install && npm run dev          # http://localhost:5173
cd backend && uv run python scripts/seed_demo.py   # demo user + 7 fictional reports
```

API docs: `http://localhost:8000/api/v1/docs` (OpenAPI generated by FastAPI).

## Tests

```bash
cd backend && uv run pytest        # 53 tests: unit, API, security, end-to-end RAG on a real PostgreSQL
cd frontend && npm run test        # Vitest
```

## Status

Works end to end locally: ingestion, retrieval, cited answers (mock provider), comparisons, evaluation and UI. **Not yet verified:** `docker compose` and the CI workflow (written, but the development machine had no Docker and the folder is not on GitHub yet), and answers from a real LLM (needs `FINSIGHT_ANTHROPIC_API_KEY`, OpenAI or Ollama).

## Next steps

Evaluate generation with a real LLM; LLM-written contextual headers; narrative summaries for comparisons; a larger evaluation corpus with public filings (SEC EDGAR); PostgreSQL row-level security; S3 storage; antivirus scanning on upload.
