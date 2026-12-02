# ADR-0004: Reranker baseline determinístico mais cross-encoder local

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

O reranking precisa funcionar sem API externa, e o projeto deve demonstrar reranking neural de verdade.

## Decisão

Entregar um reranker determinístico baseado em features (sempre disponível) e um cross-encoder ONNX local via FastEmbed como padrão. O reranker hospedado (Cohere) é opcional e dependem de chave. Qualquer fallback é registrado no trace de retrieval e fica visível na UI.

## Consequências

- **Pró:** Funciona offline e no CI; ganho mensurável sobre o baseline.
- **Contra:** O cross-encoder adiciona latência de CPU (limitada ao reranking de no máximo 30 candidatos).
