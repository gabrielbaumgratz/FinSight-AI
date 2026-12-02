# ADR-0005: O histórico da conversa nunca é evidência

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

Incluir respostas anteriores do assistente no contexto permite que um erro passado seja citado como se fosse material de origem.

## Decisão

O histórico serve apenas para condensar uma pergunta de acompanhamento em uma pergunta independente. O contexto enviado para a resposta contém somente chunks de documentos recém-recuperados. As citações só podem referenciar esses chunks.

## Consequências

- **Pró:** Toda resposta é fundamentada novamente nos documentos.
- **Contra:** Perguntas de acompanhamento reexecutam o retrieval (mitigado pelo cache de retrieval).
