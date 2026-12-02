# Dados da demo

Tudo o que aparece na demo é **sintético** e feito para testes. Nenhuma empresa, pessoa ou valor real é exibido.

## Documentos (gerados por `backend/app/evaluation/corpus.py`)

| Arquivo | Empresa | Período | Fatos úteis |
|---|---|---|---|
| `northwind_annual_report_2023.pdf` | Northwind Analytics Inc. | FY2023 | Receita de USD 1.240,5 mi; dívida de USD 640,0 mi; Harbor Retail Group ≈ 18% da receita |
| `northwind_annual_report_2024.pdf` | Northwind Analytics Inc. | FY2024 | Receita de USD 1.141,3 mi (−8,0%) após perder a Harbor Retail Group; dívida de USD 720,0 mi; 70% a taxa flutuante |
| `northwind_q3_2024_report.pdf` | Northwind Analytics Inc. | Q3 2024 | Receita de USD 274,6 mi; amortização de USD 15,0 mi do empréstimo de longo prazo |
| `solace_renewables_annual_report_2024.pdf` | Solace Renewables plc | FY2024 | EBITDA de EUR 890,5 mi; política de dividendos de 40–50% do lucro líquido |
| `solace_renewables_q2_2025_report.pdf` | Solace Renewables plc | Q2 2025 | Dívida de EUR 4.350,0 mi; **contém uma linha de prompt injection embutida** |
| `meridian_foods_annual_report_2023.pdf` | Meridian Foods Corp. | FY2023 | Lucro líquido de USD 45.800 mil |
| `meridian_foods_annual_report_2024.pdf` | Meridian Foods Corp. | FY2024 | Vendas líquidas de USD 845.200 mil; aumentos de preço ≈ 6% |
| *(enviado ao vivo)* `meridian_board_memo_pricing.txt` | Meridian Foods Corp. | — | Criado pelo script de captura/gravação para mostrar o processamento |

## Conta

Criada por `backend/scripts/seed_demo.py`, apenas para uso local: `demo@example.com` / `Demo-research-2026`, organização "Equity Research Desk", papel owner.

## Perguntas usadas

| Pergunta | Comportamento esperado |
|---|---|
| What were the main reasons for Northwind's revenue decline in 2024? | Cita o parágrafo do MD&A sobre a Harbor Retail Group (p. 1) |
| What was the revenue of Northwind in 2019? | "The provided documents do not contain sufficient evidence…" |
| Compare Northwind FY2023 vs FY2024 (tela Compare) | Receita −8,0%, resultado operacional −21,2%, lucro líquido −25,0% |

O conjunto completo de perguntas com as evidências esperadas está em `backend/app/evaluation/datasets/finsight_synthetic_v1.jsonl`.
