# Fundamentos de RAG

## O que é

**Retrieval-Augmented Generation** (geração aumentada por recuperação) é o padrão em que, antes de pedir uma resposta a um modelo de linguagem, o sistema **busca** trechos relevantes numa base de documentos e os entrega ao modelo junto com a pergunta. O modelo responde a partir desses trechos, não da própria memória.

```mermaid
flowchart LR
    Q["Pergunta"] --> R["Busca nos documentos"]
    R --> C["Trechos relevantes"]
    C --> L["LLM com instruções de ancoragem"]
    Q --> L
    L --> A["Resposta com citações"]
```

## Por que usar em finanças

| Problema de um LLM sozinho | Como o RAG resolve |
|---|---|
| Não conhece os relatórios privados da sua organização | Os relatórios são indexados e buscados a cada pergunta |
| Inventa números com confiança ("alucinação") | O modelo só pode usar números presentes nas fontes recuperadas, e o backend confere |
| Não diz de onde tirou a informação | Cada frase cita uma fonte com documento e página |
| Conhecimento congelado na data de treino | Um relatório novo fica pesquisável assim que é indexado |

Em pesquisa financeira, uma resposta sem fonte não serve: o analista precisa abrir a página e conferir. Por isso o FinSight trata a citação como parte do resultado, não como enfeite.

## As duas metades

**Offline (indexação)** — roda uma vez por documento, no worker:
extrair texto → limpar → dividir em chunks → gerar embeddings → gravar no PostgreSQL.

**Online (consulta)** — roda a cada pergunta, na API:
entender a pergunta → buscar candidatos (vetorial + texto) → fundir → reordenar (reranking) → montar o contexto → gerar a resposta → validar as citações.

Cada etapa tem seu próprio documento:

| Etapa | Documento |
|---|---|
| Ingestão de documentos | [document-ingestion.md](document-ingestion.md) |
| Embeddings | [embeddings-explained.md](embeddings-explained.md) |
| Busca vetorial | [vector-search.md](vector-search.md) |
| Busca híbrida | [hybrid-search.md](hybrid-search.md) |
| Reranking | [reranking.md](reranking.md) |
| Montagem do contexto | [context-construction.md](context-construction.md) |
| Geração da resposta | [answer-generation.md](answer-generation.md) |
| Dados financeiros | [financial-data-extraction.md](financial-data-extraction.md) |
| Avaliação | [evaluation.md](evaluation.md) |

## Onde um RAG costuma falhar

1. **A busca não encontra o trecho certo.** Nenhum modelo responde bem sem a evidência. Por isso a avaliação mede a busca separadamente (Recall@K, MRR, nDCG) antes de medir a resposta.
2. **O trecho certo foi cortado ao meio** pelo chunking (uma tabela partida, um parágrafo sem o título da seção). Tratado com chunking por seção, tabelas isoladas e cabeçalho de contexto.
3. **O modelo ignora as fontes** ou mistura períodos. Tratado com instruções estritas, fontes ordenadas por período e validação de números no backend.
4. **A pergunta não tem resposta nos documentos** e o modelo responde mesmo assim. Tratado com limiar de relevância antes da geração e perguntas sem resposta no conjunto de avaliação.

## No FinSight

- O motor de RAG fica em `backend/app/` dividido por etapa (`ingestion/`, `chunking/`, `embeddings/`, `retrieval/`, `reranking/`, `generation/`), e `app/rag/pipeline.py` orquestra tudo.
- O pipeline não depende do HTTP: a mesma função `retrieve()` atende a API de busca, a conversa e o runner de avaliação.
- A configuração usada em cada resposta (`RAGConfig`) fica gravada no `retrieval_trace` da mensagem, então qualquer resposta pode ser explicada depois.
