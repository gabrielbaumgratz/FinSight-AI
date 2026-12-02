# FinSight AI — Roadmap de Implementação e Riscos

Cada fase termina com: testes executados, funcionalidade verificada, problemas corrigidos, documentação atualizada e relatório de status.

## Status das fases

| Fase | Escopo | Status |
|---|---|---|
| 1. Arquitetura | Requisitos, arquitetura, schema, contratos da API, design do RAG, ADRs, riscos | **Concluída** |
| 2. Infraestrutura | Monorepo, esqueleto do backend, Alembic + pgvector, Redis + Celery, Compose, autenticação + isolamento por organização, CI | **Concluída** (Compose e imagens escritos, ainda não executados nesta máquina sem Docker) |
| 3. Fundação do RAG | Ingestão, extração, chunking, embeddings, retrieval híbrido, reranking, contexto, geração, validação de citações | **Concluída** |
| 4. Funcionalidades do produto | Biblioteca, workspace de pesquisa (SSE), citações, visualizador de PDF, extração financeira, comparações, dashboard, configurações | **Concluída** |
| 5. Qualidade | Framework de avaliação + dataset + relatórios, suítes de testes, auditoria de segurança, observabilidade | **Concluída** (avaliação de geração só com o provedor mock até haver chave de LLM) |
| 6. Prontidão para produção | CI/CD, documentação, screenshots, pacote de demo / vídeo, material de portfólio | Em andamento |

## Pendências conhecidas

- Rodar `docker compose up --build` e o workflow de CI pela primeira vez (exige Docker / repositório no GitHub).
- Avaliar a geração com um LLM real (Anthropic, OpenAI ou Ollama) e publicar o relatório.
- Contexto escrito por LLM (contextual retrieval), resumo narrativo nas comparações, extração de métricas assistida por LLM, fallback de busca exata para escopos pequenos, Row-Level Security no Postgres, storage S3.

## Fase 2 — Infraestrutura (definição de pronto)

- `backend/` com projeto gerenciado por `uv` (Python 3.13), app factory do FastAPI, configurações, structlog, erros no formato problem details, health checks.
- Models SQLAlchemy 2.x assíncronos + primeira migração do Alembic (todas as tabelas da Fase 1, extensão vector, coluna de FTS).
- App Celery com uma tarefa de smoke test; rate limiter baseado em Redis.
- Autenticação: register / login / rotação de refresh / logout; Argon2id; dependência de associação à organização; verificação de papéis.
- Docker Compose: postgres (pgvector), redis, api, worker, frontend; `.env.example`.
- Shell do `frontend/` com Vite + React + TS + Tailwind + shadcn/ui, com roteamento, fluxo de autenticação e alternância de tema.
- GitHub Actions: lint (ruff, mypy, eslint, tsc), testes com service containers de Postgres + Redis.
- Testes: autenticação, isolamento de associação (a org A não lê a org B), migrações aplicadas sem erro em um banco vazio.

## Fase 3 — Fundação do RAG (a ordem importa: baseline primeiro)

1. Extratores (PDF/DOCX/TXT) + persistência de páginas + limpeza — testes em fixtures sintéticas com texto conhecido.
2. Chunkers (fixed, overlap, heading-aware, table-aware, semantic) + parent-child — testes baseados em propriedades (nenhum texto perdido, nenhum limite cruzado).
3. Providers de embedding (FastEmbed local, OpenAI, Voyage, mock) + registro de modelos + criação do índice HNSW parcial.
4. Retrieval vetorial + FTS com filtro de organização obrigatório → RRF → **números de avaliação do baseline registrados**.
5. Rerankers (heuristic, cross-encoder) → medir de novo.
6. Construtor de contexto + geração fundamentada + validador de citações + caminho de evidência insuficiente.
7. Módulos avançados um de cada vez, cada um mantido apenas se a avaliação não mostrar regressão.

## Riscos técnicos

| # | Risco | Impacto | Mitigação |
|---|---|---|---|
| R1 | **Esta máquina de desenvolvimento não tem Docker, WSL, PostgreSQL, Redis nem Tesseract.** | Não é possível rodar testes de integração nem a stack completa localmente; bloqueia a verificação e os screenshots das Fases 2–6. | Instalar o Docker Desktop (exige WSL 2) — requer ação/aprovação do dono. Enquanto isso, rodam os testes unitários que não precisam de serviços. O CI roda a suíte completa em service containers. |
| R2 | Qualidade da extração de PDF (layouts de várias colunas, tabelas que cruzam páginas, relatórios escaneados) | Chunks errados → retrieval errado | Ordenação dos blocos de layout do PyMuPDF; chunking com reconhecimento de tabelas; fallback de OCR; extração inspecionável na UI; a avaliação detecta regressões. |
| R3 | Erros em valores financeiros (escala, sinal, valores reapresentados, consolidado vs. apenas controladora) | Credibilidade | Normalização determinística, verificação literal na fonte, confiança, `unverified` por padrão, endpoint de verificação humana, o LLM nunca faz aritmética. |
| R4 | A busca ANN filtrada retorna linhas de menos | Evidência ausente em escopos estreitos | Iterative index scans do pgvector 0.8+ (implementado). Fallback explícito para busca exata em escopos pequenos: planejado. |
| R5 | A troca do modelo de embedding invalida os vetores | Espaços vetoriais misturados | Linhas de embedding por modelo e índices parciais; re-embedding em background; id do modelo nas chaves de cache. |
| R6 | Prompt injection dentro dos relatórios enviados | Respostas manipuladas | Fontes como dados delimitados, sinalização de padrões de instrução na ingestão, nenhuma ferramenta disponível ao LLM, saída renderizada como Markdown sanitizado, validação de citações. |
| R7 | Custo de LLM hospedado / chaves indisponíveis no CI e para revisores | Impossível demonstrar ou testar | Modelos reais locais (embeddings + cross-encoder do FastEmbed; Ollama para geração) e um LLM mock claramente rotulado para testes determinísticos. |
| R8 | Dados de avaliação: relatórios reais têm problemas de licenciamento/reprodutibilidade | Métricas não repetíveis | Duas trilhas: (a) um **corpus sintético de empresas fictícias** gerado como PDFs com ground truth conhecido, versionado para o CI; (b) um script que baixa localmente filings públicos da SEC EDGAR (não versionados) para uma trilha com documentos reais. Ambas claramente rotuladas. |
| R9 | O download de modelos (FastEmbed ONNX) deixa o CI lento | Pipelines longos | Cache do diretório de modelos no GitHub Actions; embeddings mock para testes unitários puros. |
| R10 | A narração do vídeo exige TTS ou voz humana | Qualidade do vídeo | Produzir o MP4 a partir de gravações reais do Playwright + FFmpeg com legendas na tela; fornecer um roteiro de narração para dublagem. Nunca afirmar uma narração que não existe. |
| R11 | Host Windows vs. containers Linux (fim de linha, caminhos, Tesseract) | Atrito na configuração | `.gitattributes` forçando LF, tudo roda em containers, fallback documentado para desenvolvimento nativo. |

## Decisões em aberto (padrões escolhidos, revisar com dados de avaliação)

- Modelo local padrão de geração via Ollama (tamanho vs. qualidade em CPU).
- Se os cabeçalhos contextuais escritos por LLM superam os cabeçalhos determinísticos o bastante para justificar o custo de ingestão.
- Se o row-level security do Postgres entra como defesa em profundidade além do filtro obrigatório nos repositórios (planejado para o hardening da Fase 5).
