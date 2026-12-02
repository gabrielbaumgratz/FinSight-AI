# Roteiro do vídeo (narração em inglês)

Duração alvo: cerca de 4,5 minutos. A narração foi escrita para uma locução humana; o MP4 gerado (`docs/demo/finsight-demo.mp4`) traz as mesmas falas como legendas gravadas na imagem e **não tem faixa de voz**.

Todas as empresas e valores na tela são fictícios (corpus sintético de avaliação). As respostas vêm do **mock provider** determinístico, identificado na tela; mencione isso na narração.

| # | Tempo | Tela | Narração (em inglês) |
|---|---|---|---|
| 1 | 0:00–0:15 | Card de título | FinSight AI is a research platform for financial documents. Every answer it gives points to the page it came from. |
| 2 | 0:15–0:40 | Card do problema | Analysts spend hours searching annual and quarterly reports. A generic chatbot answers fast, but invents numbers and never says where they came from. In finance, an answer without a source is useless. |
| 3 | 0:40–1:05 | Visão geral, depois Documents | This workspace holds seven reports from three fictional companies. Each one has been parsed, split into chunks, embedded with a local model and indexed in PostgreSQL with pgvector. |
| 4 | 1:05–1:35 | Diálogo de upload, linha em processamento | Uploading a new document returns immediately. A Celery worker extracts the text, keeps page numbers, detects headings and tables, infers the company and period, and indexes it. The row turns from queued to indexed. |
| 5 | 1:35–2:10 | Research: a resposta chega em streaming | Now a question: why did Northwind's revenue fall in 2024? The system runs vector search and full-text search, fuses them with reciprocal rank fusion, and reranks the candidates with a local cross-encoder before anything is generated. |
| 6 | 2:10–2:40 | Painel Evidence, chip de citação | Each claim carries a source marker. The backend, not the model, checks that every marker exists and that every number appears in the cited source. Here the answer comes from the mock provider, so the text is extracted, not generated, and the interface says so. |
| 7 | 2:40–3:00 | Open page → destaque no PDF | One click opens the original PDF on the cited page, with the excerpt highlighted. |
| 8 | 3:00–3:20 | Trace de recuperação | The retrieval trace shows each candidate's vector rank, text rank, fused score and rerank score: the system explains itself. |
| 9 | 3:20–3:40 | Pergunta sem resposta | When the documents do not cover a question, like revenue in 2019, FinSight says so instead of guessing. |
| 10 | 3:40–4:05 | Compare | Comparisons use figures extracted from tables and computed in Python with decimals. Each value links to its page; nothing here comes from a language model. |
| 11 | 4:05–4:25 | Evaluation | Quality is measured: recall, MRR and nDCG for six retrieval configurations, plus faithfulness, citation correctness and abstention on questions that have no answer. |
| 12 | 4:25–4:45 | Card de arquitetura | Under the hood: FastAPI, Celery, PostgreSQL with pgvector, local embedding and reranking models, and a provider layer for Anthropic, OpenAI or a local model. |
| 13 | 4:45–5:00 | Card de encerramento | FinSight AI. Answers you can check. |
