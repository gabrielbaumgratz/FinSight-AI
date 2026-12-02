# ADR-0003: Reciprocal Rank Fusion para a busca híbrida

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

A similaridade de cosseno e o `ts_rank_cd` estão em escalas incomparáveis; a fusão ponderada por score exige calibração por corpus.

## Decisão

Fundir as listas de resultados vetorial e full-text com RRF (`score = sum(1 / (k + rank))`, k = 60). A fusão ponderada min-max é implementada como alternativa para avaliação.

## Consequências

- **Pró:** Robusta sem ajuste fino; fácil de explicar e testar.
- **Contra:** Ignora a magnitude dos scores; o reranker restaura a ordenação fina.
