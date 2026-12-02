# Busca híbrida

## O que é

Busca híbrida combina duas buscas que erram em casos diferentes:

| Busca | Acerta | Erra |
|---|---|---|
| Vetorial (embeddings) | Sinônimos, paráfrases ("vendas caíram" ≈ "revenue declined") | Números exatos, siglas, nomes raros |
| Full-text (palavras) | "EBITDA", "1,141.3", "Harbor Retail Group" | Vocabulário diferente da pergunta |

Rodar as duas e fundir os resultados recupera o que qualquer uma delas sozinha perderia.

## Full-text no PostgreSQL

Cada chunk tem uma coluna gerada `search_vector`:

```sql
setweight(to_tsvector('english', coalesce(section_title, '')), 'A') ||
setweight(to_tsvector('english', contextualized_content), 'B')
```

- `to_tsvector('english', …)` reduz palavras ao radical ("declined" → "declin") e remove stopwords.
- O título da seção tem peso maior (A) que o corpo (B).
- Índice GIN para consultas rápidas; ranking com `ts_rank_cd` (considera a proximidade entre os termos).

A pergunta vira uma `tsquery` com **OR** entre os termos (uma consulta com AND exigiria todas as palavras da pergunta no mesmo chunk e quase nunca acharia nada). Frases de mais de uma palavra viram `a <-> b` (palavras vizinhas). Só caracteres `[a-z0-9]` entram, então a pergunta não consegue injetar sintaxe.

## Expansão e reescrita da pergunta

Antes da busca, `app/retrieval/query.py`:

- **reescreve** abreviações: `opex` → operating expenses, `capex` → capital expenditures, `yoy` → year over year;
- **expande** com sinônimos financeiros (só na busca textual): revenue ↔ sales ↔ turnover, debt ↔ borrowings ↔ loans, profit ↔ income ↔ earnings;
- **extrai períodos** ("Q2 2025", "fiscal 2024", "first quarter") e os aplica como filtro. Se nenhum documento no escopo tiver aquele período, o filtro é removido, o fato fica registrado no trace (`query_period_filter_removed`) e o prompt avisa o modelo de que as fontes são de outros períodos.

## Fusão: Reciprocal Rank Fusion

Os scores das duas buscas não são comparáveis (cosseno vai de -1 a 1; `ts_rank_cd` não tem teto). A RRF usa só a **posição** de cada resultado:

```
score(chunk) = Σ  1 / (k + posição na lista)      com k = 60
```

Exemplo com k = 60:

| Chunk | Posição vetorial | Posição texto | Score RRF |
|---|---|---|---|
| A | 1 | — | 1/61 = 0,0164 |
| B | 3 | 1 | 1/63 + 1/61 = 0,0323 |
| C | — | 2 | 1/62 = 0,0161 |

B aparece nas duas listas e fica em primeiro, mesmo sem ser o primeiro em nenhuma. Esse é o efeito desejado: concordância entre buscas independentes é um bom sinal de relevância.

A alternativa implementada, **fusão ponderada**, normaliza cada lista para 0–1 (min-max) e soma com pesos (60% vetorial, 40% texto). Ela entra na avaliação como comparação ([ADR-0003](decisions/0003-rrf-fusion.md)).

## Multi-query (opcional)

Com um LLM real configurado, a pergunta pode gerar até 3 variações com vocabulário diferente. Cada variação roda as duas buscas, e a RRF soma todas as listas. Fica desligado por padrão e só deve ser ligado se a avaliação mostrar ganho.

## Cache

O resultado da busca fica 10 minutos em cache (Redis) com chave que inclui a organização, o `corpus_version` da organização, a pergunta normalizada, os filtros, a configuração e o modelo de embedding. Qualquer upload, edição ou exclusão incrementa o `corpus_version`, invalidando o cache da organização sem precisar varrer chaves.

## Ver na prática

`POST /api/v1/retrieval/search` devolve os chunks com `vector_rank`, `fts_rank`, `fused_score` e `rerank_score`, sem chamar o LLM. Na tela de Pesquisa, "Show retrieval trace" mostra a mesma tabela para cada resposta.
