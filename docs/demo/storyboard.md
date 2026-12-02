# Storyboard

Viewport de 1440×900, tema claro, barra do navegador oculta. Cada cena lista o que precisa estar visível e a ação que acontece.

| # | Cena | Na tela | Ação | Duração |
|---|---|---|---|---|
| 1 | Título | Nome do produto, uma linha ("Answers you can check from your own financial reports") sobre a cor de fundo ledger | Estática | 15 s |
| 2 | Problema | Três linhas curtas: horas dentro de PDFs / chatbots inventam números / sem fonte, sem resposta | Estática | 25 s |
| 3 | Visão geral | Contagens (8 documentos, 8 indexados), documentos recentes | Pausa, depois clique em **Documents** | 10 s |
| 4 | Biblioteca | Tabela com empresa, tipo, período, páginas, chunks, status | Pausa | 10 s |
| 5 | Upload | Diálogo com um memo TXT anexado, título e empresa preenchidos | Clique em **Upload and index**; a nova linha mostra Queued/Processing e depois Indexed | 30 s |
| 6 | Pesquisa | Workspace vazio com perguntas sugeridas | Digite a pergunta sobre a Northwind e pressione Enter; os tokens chegam em streaming | 30 s |
| 7 | Evidências | Resposta com chips S1–S3; painel Evidence com trechos e números de página; selo "Mock provider" visível | Clique no chip **S1** (o card fica destacado) | 25 s |
| 8 | PDF | Página do documento com o parágrafo citado destacado; painel de valores à direita | Clique em **Open page** | 20 s |
| 9 | Trace | De volta à Pesquisa; tabela do trace de recuperação | Clique em **Show retrieval trace** | 20 s |
| 10 | Sem resposta | "What was the revenue of Northwind in 2019?" → "do not contain sufficient evidence", status "Not in documents" | Digite e envie | 20 s |
| 11 | Comparação | Dois relatórios anuais da Northwind selecionados; gráfico de barras; tabela com receita de −8,0% | Marque os dois e clique em **Compare** | 25 s |
| 12 | Avaliação | Gráfico de MRR, tabela de recuperação, painel de qualidade das respostas com a nota sobre o mock | Role devagar | 20 s |
| 13 | Arquitetura | Card: React → FastAPI → motor RAG (busca híbrida, rerank, validação) → PostgreSQL + pgvector; worker Celery; provedores | Estática | 20 s |
| 14 | Encerramento | Nome do produto + linha do repositório | Estática | 15 s |
