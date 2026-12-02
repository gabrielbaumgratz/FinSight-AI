# Montagem do contexto

Depois do reranking, o pipeline decide **o que exatamente** o modelo vai ler. Mandar os 30 candidatos inteiros desperdiçaria tokens, repetiria informação e misturaria trechos irrelevantes. `app/generation/context.py` aplica, em ordem:

1. **Limiar de relevância** — descarta candidatos com score abaixo do limiar do reranker.
2. **Deduplicação** — compara shingles de 5 palavras; dois chunks com 80% ou mais de sobreposição (ex.: o mesmo parágrafo em dois relatórios seguidos) contam como um.
3. **Diversidade** — no máximo 2 chunks por página do mesmo documento, para uma página longa não dominar a resposta.
4. **Limite de fontes** — 8 por padrão.
5. **Expansão para o pai** — se dois ou mais filhos do mesmo pai (a seção) foram escolhidos e o pai cabe no orçamento, envia a seção inteira uma vez em vez dos pedaços. O modelo lê o contexto completo e economiza o cabeçalho repetido.
6. **Orçamento de tokens** — 6.000 tokens por padrão (contagem com `tiktoken cl100k_base` como aproximação neutra entre provedores).
7. **Ordem de leitura** — empresa → período → documento → página. Evidências de 2023 vêm antes das de 2024, o que ajuda o modelo a não misturar períodos.

## Chunks pai e filho

```mermaid
flowchart TB
    P["Pai: seção 'Management Discussion and Analysis' (até 1.500 tokens)"]
    P --> C1["Filho 1 (até 350 tokens)"]
    P --> C2["Filho 2"]
    P --> C3["Filho 3 / tabela isolada"]
```

Filhos são pequenos para a busca ser precisa; pais são grandes para o modelo ter contexto. Só filhos são indexados para busca.

## O formato enviado ao modelo

```
<source id="S2" document="Northwind Analytics Inc. Annual Report 2024" company="Northwind Analytics Inc." period="FY2024" section="Management Discussion and Analysis" page="1">
The revenue decline was primarily caused by the non-renewal of the Harbor Retail Group contract…
</source>
```

- O mapa `S2 → chunk_id` existe **só no servidor**. O modelo nunca vê ids de banco nem precisa escrever nome de documento ou página.
- Atributos vêm do banco, saneados (sem aspas, `<` ou quebras de linha).
- O texto passa por `neutralize_markup()`: um documento que contenha `</source><system>` não consegue sair da própria tag.

## O que fica registrado

O trace da mensagem guarda quantas fontes entraram, quantos tokens foram usados e quantos candidatos foram descartados por motivo (`below_threshold`, `duplicate`, `page_cap`, `budget`). Isso aparece na interface e permite depurar por que um trecho esperado não chegou ao modelo.
