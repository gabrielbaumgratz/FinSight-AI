# ADR-0006: Abstração de providers e política explícita de mocks

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

O sistema precisa suportar vários providers de LLM, embedding e reranking, rodar no CI sem chaves e nunca apresentar uma saída fabricada como se fosse saída real de IA.

## Decisão

Protocols Python pequenos (`LLMProvider`, `EmbeddingProvider`, `Reranker`) com registries resolvidos a partir das configurações. Os providers mock existem para testes e demos offline e carregam `is_mock = true` nas respostas da API, nas mensagens persistidas, nos logs e em um badge na UI. Um provider real que falha gera um erro; nunca é substituído silenciosamente por um mock.

## Consequências

- **Pró:** Trocar de provider é configuração, não código.
- **Pró:** Demos e testes honestos.
- **Contra:** Um pouco mais de código de ligação para carregar a flag de proveniência de ponta a ponta.
