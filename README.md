<div align="center">

# FinSight AI

**Pergunte aos seus relatórios financeiros. Receba respostas que mostram a página de onde vieram.**

Plataforma de pesquisa em documentos financeiros baseada em **RAG** (Retrieval-Augmented Generation): cada resposta cita o documento, a página e o trecho exato, e o backend confere citações e números antes de mostrar qualquer coisa. Quando os documentos não cobrem a pergunta, ela diz isso em vez de chutar.

![Python](https://img.shields.io/badge/Python-3.12-2e8b57?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-17603a?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-123d2b?style=flat-square&logo=react&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-17603a?style=flat-square&logo=postgresql&logoColor=white)
![Testes](https://img.shields.io/badge/testes-56%20backend%20%2B%205%20frontend-f07b24?style=flat-square)
![Idiomas](https://img.shields.io/badge/interface-PT%20%C2%B7%20EN%20%C2%B7%20ES-f07b24?style=flat-square)

[Ver o vídeo completo](docs/demo/finsight-demo.mp4) · [Instalar](#-instalação) · [Como usar](#-como-usar-passo-a-passo) · [Documentação](docs/README.md) · [English](README.en.md)

<img src="docs/assets/demo.gif" alt="Demonstração: uma pergunta sendo respondida com citações" width="820">

</div>

> **Sobre os dados das imagens.** Todas as empresas e números (Northwind Analytics, Solace Renewables, Meridian Foods) são **fictícios**, criados para o corpus de avaliação. As respostas das capturas vêm do **provedor simulado**, marcado como "Provedor simulado" na tela, porque a instalação usada não tinha chave de IA. Embeddings, busca e reordenação são modelos reais rodando localmente. Para respostas geradas por IA de verdade, veja [Conectar uma IA](#-conectar-uma-ia).

## Índice

- [O problema](#-o-problema)
- [Como funciona](#-como-funciona)
- [Funcionalidades](#-funcionalidades)
- [Como usar, passo a passo](#-como-usar-passo-a-passo)
- [Instalação](#-instalação)
- [Conectar uma IA](#-conectar-uma-ia)
- [Arquitetura](#-arquitetura)
- [Resultados medidos](#-resultados-medidos)
- [Estrutura do repositório](#-estrutura-do-repositório)
- [Testes](#-testes)
- [Segurança](#-segurança)
- [Documentação](#-documentação)
- [Estado do projeto e próximos passos](#-estado-do-projeto-e-próximos-passos)

## 🎯 O problema

Analistas passam horas procurando números e justificativas em PDFs longos. Um chatbot genérico responde rápido, mas **inventa números e não diz de onde tirou**. Em finanças, resposta sem fonte não serve: alguém precisa abrir a página e conferir.

O FinSight resolve isso com quatro regras:

1. **Só responde com o que está nos seus documentos.** A resposta nasce de trechos recuperados, não da memória do modelo.
2. **Toda frase aponta para a fonte.** As etiquetas laranja (`S1`, `S2`…) abrem a página e o trecho; o PDF original abre com a passagem destacada.
3. **O backend confere, não o modelo.** Marcadores inventados são removidos e todo número é procurado no texto da fonte citada.
4. **Sem evidência, sem resposta.** Se os documentos não cobrem a pergunta, o sistema diz isso.

## 🧭 Como funciona

```mermaid
flowchart LR
    A["1. Você envia<br/>PDF, Word ou texto"] --> B["2. O FinSight lê, divide<br/>em trechos e indexa"]
    B --> C["3. Você pergunta<br/>em linguagem natural"]
    C --> D["4. Busca os trechos certos<br/>e escreve citando-os"]
    D --> E["5. O backend confere<br/>citações e números"]
```

| Etapa | O que acontece | Detalhes |
|---|---|---|
| **Ingestão** | Extrai texto com página, detecta títulos e tabelas, faz OCR se preciso, infere empresa, ano, trimestre e moeda | [document-ingestion.md](docs/document-ingestion.md) |
| **Indexação** | Divide em trechos por seção (com a tabela inteira num trecho só), gera vetores com um modelo local e grava no PostgreSQL | [embeddings-explained.md](docs/embeddings-explained.md) |
| **Busca** | Busca por significado (vetorial) **e** por palavras (texto completo), combinadas por Reciprocal Rank Fusion | [hybrid-search.md](docs/hybrid-search.md) |
| **Reordenação** | Um modelo lê pergunta e trecho juntos e reordena; trechos fracos são descartados | [reranking.md](docs/reranking.md) |
| **Resposta** | O modelo recebe fontes numeradas e regras estritas; o texto chega aos poucos na tela | [answer-generation.md](docs/answer-generation.md) |
| **Conferência** | O backend remove citações inventadas e confere cada número na fonte | [answer-generation.md](docs/answer-generation.md) |

## ✨ Funcionalidades

| Área | O que faz |
|---|---|
| **Documentos** | PDF, DOCX e TXT; validação pela assinatura do arquivo; processamento em segundo plano, com nova tentativa em caso de falha; detecta duplicados |
| **Pesquisa** | Respostas em streaming com citações clicáveis, painel de evidências, escopo por documento, histórico que **nunca** vira evidência |
| **PDF com destaque** | Abre o original na página citada com o trecho marcado |
| **Dados financeiros** | Receita, lucro, EBITDA, dívida, fluxo de caixa e mais, extraídos de tabelas e frases, com página, período, moeda e escala; marcados como "conferidos na fonte" ou "não verificados" |
| **Comparação** | Relatórios lado a lado com variação calculada **em código** (nunca pela IA); recusa comparar moedas diferentes |
| **Organizações** | Um workspace por empresa ou cliente, totalmente separados; papéis de dono, admin, analista e leitor |
| **Tour guiado** | Passo a passo na primeira visita, em português, inglês e espanhol, destacando os elementos reais da tela |
| **IA à sua escolha** | Anthropic Claude, OpenAI, Google Gemini, Ollama local e qualquer serviço compatível com OpenAI, com nome de modelo livre; a chave de API é salva cifrada pela própria tela de Configurações |
| **Avaliação** | Recall@K, MRR, nDCG, fidelidade e correção das citações, com 27 perguntas (5 sem resposta) e 6 configurações comparadas |
| **Interface** | Tema claro e escuro, português, inglês e espanhol, funciona no celular |

## 📖 Como usar, passo a passo

### 1. Entre e conheça o espaço

Crie sua conta (a organização é **opcional**: se deixar em branco, o FinSight cria um workspace pessoal). Na primeira visita o **tour guiado** abre sozinho, no idioma do seu navegador; dá para reabrir pelo botão `?` no topo ou por "Tour guiado" no menu lateral.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/16-guided-tour-welcome.png" alt="Tour guiado, boas-vindas"><br><sub><b>Tour guiado</b> na primeira visita</sub></td>
<td width="50%"><img src="docs/assets/screenshots/19-getting-started-checklist.png" alt="Checklist Comece em três passos"><br><sub><b>Comece em três passos</b>: o guia mostra o progresso e pode ser dispensado no X</sub></td>
</tr>
</table>

### 2. Envie um relatório

Em **Documentos → Enviar relatório**, escolha um PDF, DOCX ou TXT (até 50 MB). Os campos são opcionais: o FinSight detecta empresa, tipo, ano e período sozinho, e o que você preencher sempre vale mais. A situação muda de *Na fila* para *Processando* e *Indexado*.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/03-document-upload.png" alt="Envio de documento"><br><sub>Envio com metadados opcionais</sub></td>
<td width="50%"><img src="docs/assets/screenshots/02-document-library.png" alt="Biblioteca de documentos"><br><sub>Biblioteca com filtros e situação de cada arquivo</sub></td>
</tr>
</table>

### 3. Pergunte

Abra **Pesquisa** e escreva como falaria com um colega: *"Quais foram os principais motivos da queda de receita em 2024?"*. Use o seletor de escopo para limitar a documentos específicos.

![Pergunta e resposta com citações](docs/assets/screenshots/06-question-and-answer.png)

### 4. Confira a fonte

Clique numa etiqueta laranja (`S1`) para ver a página e o trecho no painel **Evidência**. Quer ver o contexto? **Abrir página** leva ao PDF original com a passagem destacada. A **trilha da busca** mostra a posição de cada candidato na busca vetorial, na busca por texto e na reordenação.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/09-pdf-viewer-cited-excerpt.png" alt="PDF com o trecho citado destacado"><br><sub>PDF com o trecho citado em destaque</sub></td>
<td width="50%"><img src="docs/assets/screenshots/07-citation-and-retrieval-trace.png" alt="Trilha da busca"><br><sub>Trilha da busca: por que este trecho foi escolhido</sub></td>
</tr>
</table>

### 5. Veja o que os documentos não cobrem

Pergunte algo que não está lá (*"Qual foi a receita da Northwind em 2019?"*). A resposta é um aviso claro, com o selo **Não está nos documentos**, em vez de um número inventado.

![Pergunta sem resposta nos documentos](docs/assets/screenshots/08-unanswerable-question.png)

### 6. Compare relatórios

Em **Comparar**, marque dois ou mais relatórios. Os valores vêm das tabelas, a variação é calculada em código e cada célula leva à sua página de origem. Números não conferidos aparecem marcados.

![Comparação financeira](docs/assets/screenshots/10-financial-comparison.png)

### 7. Organize por empresa e escolha a IA

O seletor no topo do menu lateral troca de organização e cria novas. Em **Configurações** você escolhe o modelo de linguagem, os embeddings e os parâmetros da busca.

<table>
<tr>
<td width="50%"><img src="docs/assets/screenshots/18-organization-menu.png" alt="Menu de organizações"><br><sub>Uma organização por empresa ou cliente</sub></td>
<td width="50%"><img src="docs/assets/screenshots/20-settings-providers.png" alt="Provedores de IA"><br><sub>Provedores de IA: Gemini, Claude, GPT, Ollama e mais</sub></td>
</tr>
</table>

### Mais telas

<table>
<tr>
<td width="33%"><img src="docs/assets/screenshots/13-research-dark.png" alt="Tema escuro"><br><sub>Tema escuro</sub></td>
<td width="33%"><img src="docs/assets/screenshots/21-overview-portuguese.png" alt="Interface em português"><br><sub>Interface em português</sub></td>
<td width="33%"><img src="docs/assets/screenshots/11-evaluation-dashboard.png" alt="Painel de avaliação"><br><sub>Painel de avaliação</sub></td>
</tr>
</table>

## 🚀 Instalação

> **Não conhece Docker? Pode ignorar.** Docker é um programa que empacota tudo para rodar igual em qualquer máquina, útil para servidores. Para usar ou testar o FinSight no seu computador você **não precisa dele**: use a Opção A.

Primeiro baixe o projeto (ou use **Code → Download ZIP** no GitHub e extraia):

```bash
git clone https://github.com/gabrielbaumgratz/FinSight-AI.git
cd FinSight-AI
```

### Opção A: sem Docker, um comando (Windows)

Requisitos: [Python 3.12 com uv](https://docs.astral.sh/uv/) e [Node 22+](https://nodejs.org). O PostgreSQL com pgvector vem embutido, então não precisa instalar banco nem Redis.

```powershell
.\iniciar.ps1
```

O script cria o `.env` (com um segredo novo), instala as dependências, sobe API, worker e interface e abre o navegador em http://localhost:5173. Na primeira vez demora alguns minutos. A IA começa **simulada**: para usar uma de verdade, cole sua chave em **Configurações** ([veja como](#-conectar-uma-ia)). Aperte Enter na janela do script para encerrar.

### Opção B: sem Docker, passo a passo (Windows, macOS ou Linux)

Faz o mesmo que o script, só que à mão:

```bash
# 1) Backend: API + worker de processamento
cd backend
uv sync
uv run python scripts/run_local.py --worker     # API em http://localhost:8000

# 2) Frontend, em outro terminal
cd frontend
npm install
npm run dev                                      # http://localhost:5173

# 3) Dados de demonstração (opcional), com a API rodando
cd backend
uv run python scripts/seed_demo.py
```

O `seed_demo.py` cria o usuário `demo@example.com` / `Demo-research-2026` (**só para uso local**) e envia 7 relatórios fictícios. Se preferir, crie sua própria conta na tela de cadastro.

<details>
<summary><b>Problemas comuns</b></summary>

- **A API demora a subir na primeira vez, ou depois de fechar o computador sem desligar.** O PostgreSQL embutido faz uma recuperação que pode levar mais de um minuto. Espere o endereço `http://localhost:8000/readyz` responder `ok` antes de entrar.
- **"Bad Gateway" no login.** É a API ainda iniciando; espere o `readyz` e tente de novo.
- **Primeira pergunta lenta.** Os modelos locais (embeddings e reordenação) são baixados e carregados no primeiro uso.
- **OCR de PDFs escaneados.** Precisa do [Tesseract](https://github.com/tesseract-ocr/tesseract) instalado; a imagem Docker do worker já traz.
- **Porta ocupada.** Mude a porta da API com `run_local.py --port 8001` (e o proxy em `frontend/vite.config.ts`).

</details>

### Opção C: Docker (opcional, para servidor)

Requisitos: Docker Desktop (ou Docker Engine com Compose v2).

```bash
cp .env.example .env
```

Gere um segredo e cole em `FINSIGHT_JWT_SECRET` no `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Sem chave de IA, ainda dá para testar tudo: defina `FINSIGHT_DEFAULT_LLM_PROVIDER=mock` no `.env`.

```bash
docker compose up --build
```

| Serviço | Endereço |
|---|---|
| Aplicação | http://localhost:8080 |
| API e documentação interativa | http://localhost:8000/api/v1/docs |
| Jaeger (opcional) | `docker compose --profile observability up` → http://localhost:16686 |

> O `docker compose` e o workflow de CI estão escritos mas **ainda não foram executados** pelo autor (a máquina de desenvolvimento não tinha Docker). Se algo falhar, abra uma issue.

## 🔌 Conectar uma IA

As respostas precisam de um modelo de linguagem. O jeito mais fácil: **Configurações → Modelo de linguagem**, escolha o provedor, cole a chave e clique em **Salvar**. Não precisa mexer em arquivo nem reiniciar.

![Chave de API salva em Configurações](docs/assets/screenshots/22-api-key-settings.png)

- A chave é guardada **cifrada** no servidor e aparece **oculta** (só os 4 últimos caracteres).
- Para ver a chave inteira, **Mostrar** pede a senha da sua conta; ela volta a ficar oculta sozinha em 30 segundos. Só administradores veem, e cada tentativa fica na auditoria.
- Pelo `.env` também funciona (útil em servidor): a chave salva na interface tem prioridade.

| Provedor | O que colar em Configurações | Alternativa no `.env` |
|---|---|---|
| Anthropic Claude | chave de API (modelo padrão `claude-opus-5-5`) | `FINSIGHT_ANTHROPIC_API_KEY` |
| OpenAI | chave de API | `FINSIGHT_OPENAI_API_KEY` |
| Google Gemini | chave de API (`gemini-2.5-pro`, `gemini-2.5-flash` ou outro nome digitado) | `FINSIGHT_GEMINI_API_KEY` |
| Ollama (local, sem chave) | endereço, ex.: `http://localhost:11434` | `FINSIGHT_OLLAMA_BASE_URL` |
| Qualquer API compatível com OpenAI | endereço + chave (DeepSeek, Groq, OpenRouter, Mistral, vLLM…) | `FINSIGHT_CUSTOM_LLM_BASE_URL` e `FINSIGHT_CUSTOM_LLM_API_KEY` |
| Simulado (`mock`) | nada | nenhuma |

O provedor **simulado** não é IA: copia frases das fontes, serve para testar sem chave e aparece rotulado na tela. Se um provedor real falhar, a interface mostra o erro: o sistema nunca troca em silêncio por respostas simuladas. Em produção, defina `FINSIGHT_CREDENTIALS_KEY` (veja o [ADR-0011](docs/decisions/0011-encrypted-provider-credentials.md)).

## 🏗 Arquitetura

```mermaid
flowchart LR
    UI["React SPA"] -- "JSON + SSE" --> API["FastAPI"]
    API --> RAG["Motor de RAG<br/>busca híbrida · reordenação · contexto · geração · validação"]
    API -- "enfileira" --> Q[("Redis")]
    Q --> W["Worker Celery<br/>extração · trechos · embeddings · métricas"]
    RAG --> PG[("PostgreSQL + pgvector<br/>+ texto completo")]
    W --> PG
    RAG --> LLM["IA<br/>Claude · GPT · Gemini · Ollama · compatível OpenAI"]
    RAG --> EMB["Embeddings e reordenação<br/>locais (FastEmbed)"]
    W --> EMB
```

**Decisões que valem destacar** ([todas as 10 em docs/decisions](docs/decisions/README.md)):

- **Um banco só para tudo.** Vetores, texto completo e metadados ficam no PostgreSQL, então o filtro de organização está **dentro** da mesma consulta da busca.
- **Vários modelos de embedding lado a lado**, cada vetor marcado com o modelo que o gerou, com um índice HNSW por modelo. Trocar de modelo nunca mistura vetores.
- **Histórico não é evidência.** Ele só reescreve a pergunta de acompanhamento; respostas antigas nunca viram fonte.
- **Contas em código, não em IA.** Valores financeiros e variações são calculados com `Decimal` em Python.
- **Chaves só no servidor.**

## 📊 Resultados medidos

Avaliação de busca com modelos locais (`bge-small-en-v1.5` + reordenador `ms-marco-MiniLM-L-6-v2`), 22 perguntas com resposta em 7 relatórios fictícios:

| Configuração | Recall@1 | Recall@3 | MRR | nDCG@5 |
|---|---|---|---|---|
| Só vetorial | 0,795 | 0,932 | 0,913 | 0,885 |
| Só texto completo | 0,727 | 0,886 | 0,864 | 0,865 |
| Híbrida, ordem da RRF | 0,682 | 0,932 | 0,835 | 0,822 |
| **Híbrida + reordenador (padrão)** | 0,773 | **0,977** | 0,909 | 0,884 |

O reordenador recupera o que a fusão sozinha perde e tem o melhor Recall@3; neste corpus pequeno e sintético ele empata com a busca vetorial pura. A avaliação de geração foi feita só com o provedor simulado, então **não mede a qualidade de um modelo de linguagem**. Análise completa, limitações e variação entre execuções em [docs/evaluation.md](docs/evaluation.md). Para rodar:

```bash
cd backend
uv run python -m app.evaluation.runner --embedding fastembed --llm mock --report-dir ../docs/evaluation/reports
```

## 🗂 Estrutura do repositório

```text
.
├── backend/
│   ├── app/
│   │   ├── api/v1/          # rotas da API (auth, documentos, pesquisa, comparação, configurações…)
│   │   ├── ingestion/       # extração (PDF, DOCX, TXT), limpeza, metadados, injeção de instruções
│   │   ├── chunking/        # estratégias de divisão em trechos e hierarquia pai/filho
│   │   ├── embeddings/      # provedores de embedding e registro de modelos
│   │   ├── retrieval/       # busca vetorial e por texto, fusão, consulta
│   │   ├── reranking/       # reordenadores (cross-encoder local, heurístico, Cohere)
│   │   ├── generation/      # montagem do contexto, prompts, provedores de IA, validação de citações
│   │   ├── rag/             # orquestração da pergunta à resposta
│   │   ├── financial/       # extração e comparação de valores financeiros
│   │   ├── evaluation/      # corpus sintético, perguntas, métricas, relatórios
│   │   └── models/ schemas/ services/ workers/ core/ database/
│   ├── alembic/             # migrações do banco
│   ├── scripts/             # run_local.py, seed_demo.py
│   └── tests/               # unitários, API, segurança e RAG ponta a ponta
├── frontend/                # React + TypeScript + Vite + Tailwind
│   ├── src/                 # páginas, componentes, i18n, tour guiado
│   └── scripts/             # capturas de tela e gravação do vídeo
├── docs/                    # arquitetura, guias, decisões, avaliação, demo
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## ✅ Testes

```bash
cd backend && uv run pytest                  # 56 testes contra PostgreSQL real
cd backend && uv run ruff check app tests    # lint
cd frontend && npm run typecheck && npm run test && npm run build
```

Os testes do backend cobrem, entre outros: isolamento entre organizações na busca, rotação e reuso de token de sessão, upload inválido ou duplicado, falha da fila de processamento, instruções maliciosas dentro de documentos, citações inventadas, números que não estão na fonte, perguntas sem resposta, estratégias de divisão em trechos, provedores de IA e métricas de avaliação.

## 🔒 Segurança

- Chaves de API salvas pela interface ficam cifradas; ver uma chave exige a senha da conta e é auditado.
- Senhas com Argon2id; sessão com token de acesso curto e renovação rotativa, com detecção de reuso.
- Papéis por organização; uma organização **nunca** recupera documentos de outra, e isso é imposto na própria consulta de busca.
- Upload validado pela assinatura do arquivo, com limite de tamanho e proteção contra zip bomb.
- Texto de documento é tratado como **dado**: trechos que parecem instruções são sinalizados, o prompt delimita as fontes e a resposta passa pelo validador.
- Limite de requisições, auditoria de ações e logs sem texto de documento nem segredos.

Detalhes e checklist OWASP em [docs/security.md](docs/security.md).

## 📚 Documentação

| Guia | Assunto |
|---|---|
| [Primeiros passos](docs/getting-started.md) | Docker, sem Docker, variáveis, testes |
| [Fundamentos de RAG](docs/rag-fundamentals.md) | O que é RAG e onde costuma falhar |
| [Ingestão](docs/document-ingestion.md) · [Embeddings](docs/embeddings-explained.md) · [Busca vetorial](docs/vector-search.md) · [Busca híbrida](docs/hybrid-search.md) | Como os documentos viram busca |
| [Reordenação](docs/reranking.md) · [Contexto](docs/context-construction.md) · [Resposta](docs/answer-generation.md) | Como a resposta é montada e conferida |
| [Dados financeiros](docs/financial-data-extraction.md) | Extração, normalização e comparações |
| [Avaliação](docs/evaluation.md) · [Segurança](docs/security.md) · [Deploy](docs/deployment.md) | Qualidade, proteção e produção |
| [Arquitetura](docs/architecture.md) · [Banco de dados](docs/database-schema.md) · [API](docs/api-contracts.md) · [Decisões](docs/decisions/README.md) | Visão técnica |
| [Material de portfólio](docs/portfolio.md) · [Demonstração](docs/demo/) | Textos prontos e roteiro do vídeo |

## 🧪 Estado do projeto e próximos passos

Funciona de ponta a ponta localmente: ingestão, busca, respostas citadas, comparações, avaliação e interface.

**Ainda não verificado:** o `docker compose` e o workflow de CI (escritos, nunca executados) e respostas de um modelo de linguagem real (exige uma chave ou o Ollama). A interface está traduzida (português, inglês e espanhol); mensagens de erro vindas da API e alguns textos gerados pelo backend continuam em inglês.

**Próximos passos:** avaliar a geração com um modelo real e publicar o relatório; corpus de avaliação maior com relatórios públicos reais (SEC EDGAR); resumo narrativo nas comparações; contexto escrito por IA para melhorar a busca; Row-Level Security no PostgreSQL; armazenamento S3; antivírus no upload.

## 👤 Autor

Feito por **Gabriel Baumgratz** · [github.com/gabrielbaumgratz](https://github.com/gabrielbaumgratz)

**Licença:** [MIT](LICENSE).
