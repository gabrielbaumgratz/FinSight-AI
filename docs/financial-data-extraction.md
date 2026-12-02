# Extração de dados financeiros

## Objetivo

Além de responder perguntas, o FinSight extrai indicadores (receita, lucro operacional, lucro líquido, EBITDA, ativos, passivos, dívida total, fluxo de caixa operacional, despesas operacionais, lucro bruto) para permitir comparações entre períodos e empresas. A regra central: **nenhum número é calculado por um modelo de linguagem** ([ADR-0007](decisions/0007-deterministic-financial-calculations.md)).

## De onde vêm os números

| Método | Fonte | Exemplo |
|---|---|---|
| `table` | Linhas de tabelas Markdown cujo rótulo casa com um indicador | `| Total revenue | 1,141.3 | 1,240.5 |` |
| `pattern` | Frases com rótulo + verbo + valor | "Net income was USD 112.6 million" |

Cada valor extraído guarda:

| Campo | Exemplo |
|---|---|
| `value_raw` | `1,141.3` (texto original) |
| `value` | `1141300000` (unidades base, `NUMERIC(28,6)`) |
| `scale` | `millions` (de "(in USD millions)" na legenda) |
| `currency` | `USD` |
| `period_label`, `fiscal_year`, `fiscal_period` | `FY2024`, 2024, `FY` (do cabeçalho da coluna) |
| `consolidation` | `consolidated`, `non_consolidated` ou `unknown` |
| `page_number`, `chunk_id` | Onde o número está |
| `confidence` | 0,5 + 0,2 (escala conhecida) + 0,2 (período conhecido) + 0,1 (moeda conhecida) |
| `verification_status` | `unverified`, `source_verified`, `user_verified`, `rejected` |

## Normalização

`app/financial/normalize.py` usa `Decimal`, nunca `float`:

- `(1,234.5)` → −1234.5 (parênteses = negativo, convenção contábil)
- `1,141.3` com escala "millions" → 1.141.300.000
- `—`, `n/a`, percentuais → ignorados como valor monetário

## Verificação

Todo número começa **não verificado**. Ele vira `source_verified` só se o texto bruto aparece literalmente no chunk de origem. Um analista pode marcar como "checked" (`user_verified`) ou rejeitar na tela do documento; a ação fica na auditoria.

## Comparações

`POST /comparisons` monta uma tabela documentos × indicadores:

- Escolhe, por documento, o valor do **próprio período do documento** com melhor status de verificação e maior confiança.
- Calcula variação absoluta e percentual em Python (`Decimal`, duas casas).
- **Recusa comparar** quando a moeda difere ou o escopo de consolidação difere, e diz o motivo na célula.
- Valores ausentes aparecem como "—", nunca como zero.
- Notas avisam quando há valores não verificados ou empresas diferentes.

Na interface, o gráfico de barras mostra o indicador escolhido em cinza, com o relatório mais recente na cor de dados, e cada célula da tabela leva à página de origem.

## Limitações

- Rótulos fora da lista conhecida (ex.: "Turnover from continuing operations") não são reconhecidos; a lista está em `app/financial/extract.py`.
- Tabelas com várias linhas de cabeçalho ou colunas de notas podem gerar períodos errados — por isso o status começa como não verificado.
- A extração assistida por LLM (com a mesma verificação literal) está prevista como trabalho futuro.
