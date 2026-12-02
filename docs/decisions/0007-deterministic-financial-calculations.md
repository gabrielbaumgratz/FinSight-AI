# ADR-0007: Valores financeiros são extraídos e calculados de forma determinística

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

LLMs cometem erros de aritmética e de unidade/escala, e os números financeiros precisam ser rastreáveis até uma página.

## Decisão

Os candidatos a métrica vêm de tabelas e linhas com rótulo, normalizados com `Decimal` (sinal, escala, moeda). Toda métrica guarda seu chunk e página de origem e começa como `unverified`; `source_verified` exige que o valor bruto apareça literalmente na fonte. Comparações e taxas de crescimento são calculadas em Python. O LLM só pode narrar uma tabela fornecida, com citações.

## Consequências

- **Pró:** Números reproduzíveis e auditáveis.
- **Contra:** Recall menor que o da extração livre por LLM; a extração opcional por LLM fica restrita à mesma verificação literal.
