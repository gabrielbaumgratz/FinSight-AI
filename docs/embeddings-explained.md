# Embeddings

## O que são

Um **embedding** é um vetor de números (no modelo padrão, 384 números) que representa o significado de um texto. Textos com significado parecido ficam com vetores próximos, mesmo sem palavras em comum:

| Texto A | Texto B | Palavras em comum | Significado |
|---|---|---|---|
| "Revenue declined 8%" | "Sales fell compared to last year" | nenhuma | parecido |
| "Interest rate risk" | "Interest paid to shareholders as dividends" | "interest" | diferente |

A proximidade é medida pela **similaridade de cosseno**: o cosseno do ângulo entre os dois vetores (1 = mesma direção). Como o FinSight normaliza todos os vetores para comprimento 1, o cosseno é só o produto escalar.

## Por que usar

A busca por palavras falha quando a pergunta usa vocabulário diferente do documento ("vendas" × "revenue", "endividamento" × "borrowings"). Embeddings capturam essas equivalências. Eles falham no caso oposto — números exatos, siglas, nomes próprios — e por isso o FinSight combina os dois tipos de busca ([hybrid-search.md](hybrid-search.md)).

## Como funcionam internamente

O modelo padrão, `BAAI/bge-small-en-v1.5`, é um transformer pequeno (33 milhões de parâmetros). O texto vira tokens, passa por 12 camadas de atenção, e o vetor final resume o texto inteiro. Ele foi treinado com pares (pergunta, passagem relevante) para que perguntas fiquem perto das passagens que as respondem. Por isso as **perguntas** recebem um prefixo de instrução ("Represent this sentence for searching relevant passages: ") e as **passagens** não.

O FinSight roda o modelo via **FastEmbed** em ONNX, na CPU, sem chave de API: é um modelo real, baixado uma vez para `.model_cache`.

## No FinSight

```mermaid
flowchart LR
    C["Chunks filhos"] --> H["Cabeçalho de contexto + texto"]
    H --> B["Lotes de 64"]
    B --> P{"Provedor"}
    P --> F["FastEmbed local (padrão)"]
    P --> O["OpenAI"]
    P --> V["Voyage (voyage-finance-2)"]
    P --> M["Mock por hashing (testes)"]
    F --> N["Normalização L2"]
    O --> N
    V --> N
    M --> N
    N --> DB["chunk_embeddings (chunk, modelo, vetor)"]
```

- **Contextual retrieval determinístico**: antes de virar embedding, cada chunk recebe um cabeçalho como `[Northwind Analytics Inc. · Annual Report · FY2024 · Section: Risk Factors · p. 2]`. Um trecho que diz só "a receita caiu 8%" passa a carregar de qual empresa e período ele fala.
- **Um vetor por modelo**: a tabela `chunk_embeddings` tem chave `(chunk_id, embedding_model_id)` e coluna `vector` sem dimensão fixa. Cada modelo registrado ganha seu próprio índice HNSW parcial ([ADR-0002](decisions/0002-multi-model-embedding-storage.md)). Trocar de modelo nunca mistura espaços vetoriais diferentes; documentos antigos são reprocessados para ganhar o vetor novo.
- **Provedor mock**: `MockHashEmbedding` faz hashing de palavras e bigramas. Captura sobreposição lexical, não significado. Existe para os testes rodarem sem baixar modelos e é marcado `is_mock` nos metadados da versão e na interface.

## Vantagens e limitações

| Vantagens | Limitações |
|---|---|
| Encontra sinônimos e paráfrases | Fraco com números exatos ("1,141.3") e siglas raras |
| Funciona com perguntas em linguagem natural | Modelo pequeno, treinado em inglês: perguntas em português funcionam pior |
| Local, gratuito, reprodutível no CI | Trocar de modelo exige reindexar |

Para corpora em português, uma opção é um modelo multilíngue (ex.: via OpenAI ou Voyage), trocado na tela de Settings.
