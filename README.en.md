<div align="center">

# FinSight AI

**Ask your financial reports. Get answers that show the page they came from.**

A financial document research platform built on **RAG** (Retrieval-Augmented Generation): every answer cites the document, page and exact excerpt, and the backend checks citations and numbers before showing anything. When the documents don't cover the question, it says so instead of guessing.

![Python](https://img.shields.io/badge/Python-3.12-2e8b57?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-17603a?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-123d2b?style=flat-square&logo=react&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-17603a?style=flat-square&logo=postgresql&logoColor=white)
![Tests](https://img.shields.io/badge/tests-56%20backend%20%2B%205%20frontend-f07b24?style=flat-square)
![Languages](https://img.shields.io/badge/UI-PT%20%C2%B7%20EN%20%C2%B7%20ES-f07b24?style=flat-square)

[Full video](docs/demo/finsight-demo.mp4) · [Install](#-installation) · [How to use](#-how-to-use-step-by-step) · [Docs](docs/README.md) · [Português](README.md)

<img src="docs/assets/demo.gif" alt="Demo: a question answered with citations" width="820">

</div>

> **About the data in the images.** All companies and figures (Northwind Analytics, Solace Renewables, Meridian Foods) are **fictional**, made for the evaluation corpus. The answers in the screenshots come from the **mock provider**, labeled on screen, because the installation used had no AI key. Embeddings, search and reranking are real models running locally. For real AI-generated answers, see [Connect an AI](#-connect-an-ai).

## Contents

- [The problem](#-the-problem)
- [How it works](#-how-it-works)
- [Features](#-features)
- [How to use, step by step](#-how-to-use-step-by-step)
- [Installation](#-installation)
- [Connect an AI](#-connect-an-ai)
- [Architecture](#-architecture)
- [Measured results](#-measured-results)
- [Repository layout](#-repository-layout)
- [Tests](#-tests)
- [Security](#-security)
- [Documentation](#-documentation)
- [Status and next steps](#-status-and-next-steps)

## 🎯 The problem

Analysts spend hours hunting for numbers and rationale in long PDFs. A generic chatbot answers fast, but **makes up figures and doesn't say where they came from**. In finance, an unsourced answer is useless: someone has to open the page and check.

FinSight follows four rules:

1. **It only answers from your documents.** Answers are built from retrieved passages, not the model's memory.
2. **Every sentence points to its source.** Orange tags (`S1`, `S2`…) open the page and excerpt; the original PDF opens with the passage highlighted.
3. **The backend checks, not the model.** Invented markers are removed and every number is looked up in the cited source text.
4. **No evidence, no answer.** If the documents don't cover the question, the system says so.

## 🧭 How it works

```mermaid
flowchart LR
    A["1. You upload<br/>PDF, Word or text"] --> B["2. FinSight reads, splits<br/>into passages and indexes"]
    B --> C["3. You ask<br/>in plain language"]
    C --> D["4. It finds the right passages<br/>and writes citing them"]
    D --> E["5. The backend checks<br/>citations and numbers"]
```

| Stage | What happens | Details |
|---|---|---|
| **Ingestion** | Extracts text with pages, detects headings and tables, runs OCR if needed, infers company, year, quarter and currency | [document-ingestion.md](docs/document-ingestion.md) |
| **Indexing** | Splits by section (a whole table stays in one passage), creates vectors with a local model and stores them in PostgreSQL | [embeddings-explained.md](docs/embeddings-explained.md) |
| **Search** | Search by meaning (vector) **and** by words (full text), merged with Reciprocal Rank Fusion | [hybrid-search.md](docs/hybrid-search.md) |
| **Reranking** | A model reads question and passage together and reorders; weak passages are dropped | [reranking.md](docs/reranking.md) |
| **Answer** | The model gets numbered sources and strict rules; text streams to the screen | [answer-generation.md](docs/answer-generation.md) |
| **Verification** | The backend removes invented citations and checks each number against the source | [answer-generation.md](docs/answer-generation.md) |

## ✨ Features

| Area | What it does |
|---|---|
| **Documents** | PDF, DOCX and TXT; validated by file signature; background processing with retries; duplicate detection |
| **Research** | Streaming answers with clickable citations, evidence panel, per-document scope, history that **never** becomes evidence |
| **Highlighted PDF** | Opens the original at the cited page with the excerpt marked |
| **Financial data** | Revenue, income, EBITDA, debt, cash flow and more, extracted from tables and sentences, with page, period, currency and scale; marked "verified in source" or "unverified" |
| **Comparison** | Reports side by side with variation computed **in code** (never by the AI); refuses to compare different currencies |
| **Organizations** | One workspace per company or client, fully separated; owner, admin, analyst and viewer roles |
| **Guided tour** | First-visit walkthrough in English, Portuguese and Spanish, highlighting real UI elements |
| **Your choice of AI** | Anthropic Claude, OpenAI, Google Gemini, local Ollama and any OpenAI-compatible service, with free-form model names; the API key is saved encrypted from the Settings screen itself |
| **Evaluation** | Recall@K, MRR, nDCG, faithfulness and citation correctness, with 27 questions (5 unanswerable) and 6 configurations compared |
| **Interface** | Light and dark themes, English, Portuguese and Spanish, works on mobile |

## 📖 How to use, step by step

### 1. Sign in and get oriented

Create your account (the organization is **optional**: leave it blank and FinSight creates a personal workspace). On the first visit the **guided tour** opens by itself, in your browser's language; reopen it with the `?` button in the top bar.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/16-guided-tour-welcome.png" alt="Guided tour, welcome"><br><sub><b>Guided tour</b> on the first visit</sub></td>
<td width="50%"><img src="docs/assets/screenshots/19-getting-started-checklist.png" alt="Get started in three steps checklist"><br><sub><b>Get started in three steps</b>: shows progress and can be dismissed with the X</sub></td>
</tr>
</table>

### 2. Upload a report

Under **Documents → Upload report**, pick a PDF, DOCX or TXT (up to 50 MB). The fields are optional: FinSight detects company, type, year and period on its own, and what you fill in always wins. Status moves from *Queued* to *Processing* to *Indexed*.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/03-document-upload.png" alt="Document upload"><br><sub>Upload with optional metadata</sub></td>
<td width="50%"><img src="docs/assets/screenshots/02-document-library.png" alt="Document library"><br><sub>Library with filters and per-file status</sub></td>
</tr>
</table>

### 3. Ask

Open **Research** and write as you would to a colleague: *"What were the main reasons for the revenue decline in 2024?"*. Use the scope selector to limit it to specific documents.

![Question and answer with citations](docs/assets/screenshots/06-question-and-answer.png)

### 4. Check the source

Click an orange tag (`S1`) to see the page and excerpt in the **Evidence** panel. Want context? **Open page** takes you to the original PDF with the passage highlighted. The **retrieval trace** shows each candidate's rank in vector search, full-text search and reranking.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/09-pdf-viewer-cited-excerpt.png" alt="PDF with the cited excerpt highlighted"><br><sub>PDF with the cited excerpt highlighted</sub></td>
<td width="50%"><img src="docs/assets/screenshots/07-citation-and-retrieval-trace.png" alt="Retrieval trace"><br><sub>Retrieval trace: why this passage was chosen</sub></td>
</tr>
</table>

### 5. See what the documents don't cover

Ask something that isn't there (*"What was Northwind's revenue in 2019?"*). The answer is a clear notice instead of an invented number.

![Unanswerable question](docs/assets/screenshots/08-unanswerable-question.png)

### 6. Compare reports

Under **Compare**, select two or more reports. Values come from the tables, variation is computed in code and every cell links to its source page. Unverified numbers are flagged.

![Financial comparison](docs/assets/screenshots/10-financial-comparison.png)

### 7. Organize by company and pick the AI

The switcher at the top of the sidebar changes organization and creates new ones. Under **Settings** you choose the language model, embeddings and search parameters.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/18-organization-menu.png" alt="Organization menu"><br><sub>One organization per company or client</sub></td>
<td width="50%"><img src="docs/assets/screenshots/20-settings-providers.png" alt="AI providers"><br><sub>AI providers: Gemini, Claude, GPT, Ollama and more</sub></td>
</tr>
</table>

### More screens

<table>
<tr>
<td width="33%"><img src="docs/assets/screenshots/13-research-dark.png" alt="Dark theme"><br><sub>Dark theme</sub></td>
<td width="33%"><img src="docs/assets/screenshots/21-overview-portuguese.png" alt="Interface in Portuguese"><br><sub>Interface in Portuguese</sub></td>
<td width="33%"><img src="docs/assets/screenshots/11-evaluation-dashboard.png" alt="Evaluation dashboard"><br><sub>Evaluation dashboard</sub></td>
</tr>
</table>

## 🚀 Installation

> **Never heard of Docker? You can ignore it.** Docker packages everything to run the same on any machine, which is useful for servers. To use or try FinSight on your own computer you **don't need it**: use Option A.

First get the project (or use **Code → Download ZIP** on GitHub and extract it):

```bash
git clone https://github.com/gabrielbaumgratz/FinSight-AI.git
cd FinSight-AI
```

### Option A: no Docker, one command (Windows)

Requires [Python 3.12 with uv](https://docs.astral.sh/uv/) and [Node 22+](https://nodejs.org). PostgreSQL with pgvector is embedded, so there is no database or Redis to install.

```powershell
.\iniciar.ps1
```

The script creates `.env` (with a fresh secret), installs dependencies, starts the API, worker and UI, and opens http://localhost:5173. The first run takes a few minutes. The AI starts **mocked**: to use a real one, paste your key in **Settings** ([how](#-connect-an-ai)). Press Enter in the script window to stop everything.

### Option B: no Docker, step by step (Windows, macOS or Linux)

Does the same as the script, by hand:

```bash
# 1) Backend: API + processing worker
cd backend
uv sync
uv run python scripts/run_local.py --worker     # API at http://localhost:8000

# 2) Frontend, in another terminal
cd frontend
npm install
npm run dev                                      # http://localhost:5173

# 3) Demo data (optional), with the API running
cd backend
uv run python scripts/seed_demo.py
```

`seed_demo.py` creates the user `demo@example.com` / `Demo-research-2026` (**local use only**) and uploads 7 fictional reports. Or just create your own account on the sign-up screen.

<details>
<summary><b>Common problems</b></summary>

- **The API is slow to start the first time, or after an unclean shutdown.** Embedded PostgreSQL runs a recovery that can take over a minute. Wait for `http://localhost:8000/readyz` to answer `ok` before signing in.
- **"Bad Gateway" on sign-in.** The API is still starting; wait for `readyz` and retry.
- **First question is slow.** The local models (embeddings and reranker) are downloaded and loaded on first use.
- **OCR for scanned PDFs.** Needs [Tesseract](https://github.com/tesseract-ocr/tesseract) installed; the worker's Docker image already includes it.
- **Port in use.** Change the API port with `run_local.py --port 8001` (and the proxy in `frontend/vite.config.ts`).

</details>

### Option C: Docker (optional, for servers)

Requires Docker Desktop (or Docker Engine with Compose v2).

```bash
cp .env.example .env
```

Generate a secret and paste it into `FINSIGHT_JWT_SECRET` in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

With no AI key you can still try everything: set `FINSIGHT_DEFAULT_LLM_PROVIDER=mock` in `.env`.

```bash
docker compose up --build
```

| Service | Address |
|---|---|
| App | http://localhost:8080 |
| API and interactive docs | http://localhost:8000/api/v1/docs |
| Jaeger (optional) | `docker compose --profile observability up` → http://localhost:16686 |

> `docker compose` and the CI workflow are written but **have not been run yet** by the author (the development machine had no Docker). If something fails, please open an issue.

## 🔌 Connect an AI

Answers need a language model. The easiest way: **Settings → Language model**, pick the provider, paste the key and click **Save**. No file editing, no restart.

![API key saved in Settings](docs/assets/screenshots/22-api-key-settings.png)

- The key is stored **encrypted** on the server and shown **hidden** (only the last 4 characters).
- To see the full key, **Show** asks for your account password; it hides itself again after 30 seconds. Only admins can view it, and every attempt is audited.
- The `.env` works too (handy on a server): a key saved in the UI takes priority.

| Provider | What to paste in Settings | `.env` alternative |
|---|---|---|
| Anthropic Claude | API key (default model `claude-opus-5-5`) | `FINSIGHT_ANTHROPIC_API_KEY` |
| OpenAI | API key | `FINSIGHT_OPENAI_API_KEY` |
| Google Gemini | API key (`gemini-2.5-pro`, `gemini-2.5-flash` or any typed name) | `FINSIGHT_GEMINI_API_KEY` |
| Ollama (local, no key) | address, e.g. `http://localhost:11434` | `FINSIGHT_OLLAMA_BASE_URL` |
| Any OpenAI-compatible API | address + key (DeepSeek, Groq, OpenRouter, Mistral, vLLM…) | `FINSIGHT_CUSTOM_LLM_BASE_URL` and `FINSIGHT_CUSTOM_LLM_API_KEY` |
| Mock (`mock`) | nothing | none |

The **mock** provider is not AI: it copies sentences from the sources, is for testing without a key, and is labeled on screen. If a real provider fails, the UI shows the error: the system never silently falls back to mock answers. In production, set `FINSIGHT_CREDENTIALS_KEY` (see [ADR-0011](docs/decisions/0011-encrypted-provider-credentials.md); the ADRs are in Portuguese).

## 🏗 Architecture

```mermaid
flowchart LR
    UI["React SPA"] -- "JSON + SSE" --> API["FastAPI"]
    API --> RAG["RAG engine<br/>hybrid search · rerank · context · generation · validation"]
    API -- "enqueues" --> Q[("Redis")]
    Q --> W["Celery worker<br/>extraction · chunking · embeddings · metrics"]
    RAG --> PG[("PostgreSQL + pgvector<br/>+ full-text")]
    W --> PG
    RAG --> LLM["AI<br/>Claude · GPT · Gemini · Ollama · OpenAI-compatible"]
    RAG --> EMB["Embeddings and reranking<br/>local (FastEmbed)"]
    W --> EMB
```

**Decisions worth highlighting** ([all in docs/decisions](docs/decisions/README.md)):

- **One database for everything.** Vectors, full text and metadata live in PostgreSQL, so the organization filter is **inside** the same query as the search.
- **Several embedding models side by side**, each vector tagged with the model that made it, with one HNSW index per model. Switching models never mixes vectors.
- **History is not evidence.** It only rewrites follow-up questions; old answers never become sources.
- **Math in code, not in AI.** Financial values and variations are computed with `Decimal` in Python.
- **Keys on the server only.**

## 📊 Measured results

Retrieval evaluation with local models (`bge-small-en-v1.5` + `ms-marco-MiniLM-L-6-v2` reranker), 22 answerable questions over 7 fictional reports:

| Configuration | Recall@1 | Recall@3 | MRR | nDCG@5 |
|---|---|---|---|---|
| Vector only | 0.795 | 0.932 | 0.913 | 0.885 |
| Full-text only | 0.727 | 0.886 | 0.864 | 0.865 |
| Hybrid, RRF order | 0.682 | 0.932 | 0.835 | 0.822 |
| **Hybrid + reranker (default)** | 0.773 | **0.977** | 0.909 | 0.884 |

The reranker recovers what fusion alone loses and has the best Recall@3; on this small synthetic corpus it ties with pure vector search. Generation was evaluated with the mock provider only, so it **does not measure a language model's quality**. Full analysis, limitations and run-to-run variance in [docs/evaluation.md](docs/evaluation.md). To run it:

```bash
cd backend
uv run python -m app.evaluation.runner --embedding fastembed --llm mock --report-dir ../docs/evaluation/reports
```

## 🗂 Repository layout

```text
.
├── backend/
│   ├── app/
│   │   ├── api/v1/          # API routes (auth, documents, research, comparison, settings…)
│   │   ├── ingestion/       # extraction (PDF, DOCX, TXT), cleaning, metadata, injection checks
│   │   ├── chunking/        # chunking strategies and parent/child hierarchy
│   │   ├── embeddings/      # embedding providers and model registry
│   │   ├── retrieval/       # vector and full-text search, fusion, query
│   │   ├── reranking/       # rerankers (local cross-encoder, heuristic, Cohere)
│   │   ├── generation/      # context building, prompts, AI providers, citation validation
│   │   ├── rag/             # orchestration from question to answer
│   │   ├── financial/       # financial value extraction and comparison
│   │   ├── evaluation/      # synthetic corpus, questions, metrics, reports
│   │   └── models/ schemas/ services/ workers/ core/ database/
│   ├── alembic/             # database migrations
│   ├── scripts/             # run_local.py, seed_demo.py
│   └── tests/               # unit, API, security and end-to-end RAG
├── frontend/                # React + TypeScript + Vite + Tailwind
│   ├── src/                 # pages, components, i18n, guided tour
│   └── scripts/             # screenshots and video recording
├── docs/                    # architecture, guides, decisions, evaluation, demo
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## ✅ Tests

```bash
cd backend && uv run pytest                  # 56 tests against a real PostgreSQL
cd backend && uv run ruff check app tests    # lint
cd frontend && npm run typecheck && npm run test && npm run build
```

Backend tests cover, among others: isolation between organizations in search, session token rotation and reuse, invalid or duplicate uploads, processing-queue failure, malicious instructions inside documents, invented citations, numbers missing from the source, unanswerable questions, chunking strategies, AI providers and evaluation metrics.

## 🔒 Security

- API keys saved from the UI are stored encrypted; viewing one requires the account password and is audited.
- Passwords with Argon2id; sessions with a short-lived access token and rotating refresh, with reuse detection.
- Per-organization roles; one organization **never** retrieves another's documents, enforced in the search query itself.
- Uploads validated by file signature, with size limits and zip-bomb protection.
- Document text is treated as **data**: instruction-like passages are flagged, the prompt delimits sources and the answer goes through the validator.
- Rate limiting, action auditing, and logs with no document text or secrets.

Details and the OWASP checklist in [docs/security.md](docs/security.md).

## 📚 Documentation

The technical docs are written in Portuguese.

| Guide | Topic |
|---|---|
| [Getting started](docs/getting-started.md) | Docker, without Docker, variables, tests |
| [RAG fundamentals](docs/rag-fundamentals.md) | What RAG is and where it usually fails |
| [Ingestion](docs/document-ingestion.md) · [Embeddings](docs/embeddings-explained.md) · [Vector search](docs/vector-search.md) · [Hybrid search](docs/hybrid-search.md) | How documents become searchable |
| [Reranking](docs/reranking.md) · [Context](docs/context-construction.md) · [Answers](docs/answer-generation.md) | How the answer is built and checked |
| [Financial data](docs/financial-data-extraction.md) | Extraction, normalization and comparisons |
| [Evaluation](docs/evaluation.md) · [Security](docs/security.md) · [Deployment](docs/deployment.md) | Quality, protection and production |
| [Architecture](docs/architecture.md) · [Database](docs/database-schema.md) · [API](docs/api-contracts.md) · [Decisions](docs/decisions/README.md) | Technical overview |
| [Portfolio material](docs/portfolio.md) · [Demo](docs/demo/) | Ready-made text and video script |

## 🧪 Status and next steps

Works end to end locally: ingestion, search, cited answers, comparisons, evaluation and UI.

**Not yet verified:** `docker compose` and the CI workflow (written, never run) and answers from a real language model (needs a key or Ollama). The UI is translated (English, Portuguese, Spanish); API error messages and some backend-generated text remain in English.

**Next steps:** evaluate generation with a real model and publish the report; a larger evaluation corpus with real public filings (SEC EDGAR); narrative summaries in comparisons; AI-written context to improve retrieval; PostgreSQL Row-Level Security; S3 storage; antivirus on upload.

## 👤 Author

Made by **Gabriel Baumgratz** · [github.com/gabrielbaumgratz](https://github.com/gabrielbaumgratz)

**License:** [MIT](LICENSE).
