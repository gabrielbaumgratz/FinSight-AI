# Reranking

## O que é

A busca híbrida é rápida porque compara a pergunta com vetores e índices pré-calculados, sem ler cada chunk junto com a pergunta. O **reranking** pega os melhores candidatos (30 por padrão) e os reordena com um modelo que lê **pergunta e chunk juntos**, o que é mais preciso e mais caro — por isso só roda sobre poucos candidatos.

```mermaid
flowchart LR
    H["Busca híbrida: centenas de chunks em milissegundos"] --> T["Top 30 pela RRF"]
    T --> X["Reranker lê pergunta + chunk"]
    X --> S["Score 0–1 por candidato"]
    S --> F["Ordem final + limiar de evidência"]
```

## Bi-encoder × cross-encoder

| | Embedding (bi-encoder) | Cross-encoder |
|---|---|---|
| Entrada | Pergunta e chunk separados | Pergunta e chunk na mesma sequência |
| Pode pré-calcular? | Sim, na indexação | Não, depende da pergunta |
| Custo por pergunta | 1 embedding | 1 inferência por candidato |
| Precisão | Boa | Melhor: a atenção cruza palavras da pergunta com o trecho |

## Rerankers do FinSight

| Nome | Como funciona | Quando |
|---|---|---|
| `cross_encoder` (padrão) | `Xenova/ms-marco-MiniLM-L-6-v2` em ONNX via FastEmbed, local. O logit vira probabilidade com sigmoide | Sempre disponível, sem chave |
| `heuristic` | Determinístico: cobertura dos termos da pergunta (45%), sinônimos (15%), números e anos citados (15%), posição na RRF (15%), seção financeira (5%), tabela para pergunta numérica (5%), penalidade para OCR | Baseline e fallback |
| `cohere` | API `rerank-v3.5` | Quando `FINSIGHT_COHERE_API_KEY` existir |

Todos devolvem score entre 0 e 1, então o **limiar de evidência** tem o mesmo significado para qualquer reranker: abaixo dele, o chunk não vai para o contexto. Se nenhum chunk passa, a resposta é "os documentos não contêm evidência suficiente" — sem chamar o LLM.

## Fallback explícito

Se o reranker configurado falha (modelo não baixou, API fora do ar), o pipeline usa o heurístico **e registra** `reranker:cross_encoder->heuristic` em `fallbacks` no trace. A interface mostra a lista de fallbacks junto da resposta. Nada é trocado em silêncio ([ADR-0004](decisions/0004-baseline-and-local-rerankers.md)).

## Medindo o efeito

O runner de avaliação compara a ordem só da RRF (`hybrid_rrf_fusion_order`) com os rerankers heurístico e cross-encoder. Os números estão em [evaluation.md](evaluation.md).

## Onde está no código

`app/reranking/rerankers.py`, chamado em `app/rag/pipeline.py` dentro de `asyncio.to_thread` (inferência síncrona em CPU fora do event loop).
