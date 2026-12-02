# Ingestão de documentos

## O que acontece com um upload

```mermaid
flowchart TD
    U["POST /documents"] --> V["Validação: assinatura binária, tamanho, extensão"]
    V --> S["Storage por hash SHA-256"]
    S --> J["documents + document_versions + processing_jobs (uma transação)"]
    J --> Q["Celery: ingest_document_version"]
    Q --> E["Extração por formato"]
    E --> C["Limpeza e seções"]
    C --> M["Metadados inferidos"]
    M --> K["Chunks pai e filho"]
    K --> EM["Embeddings em lote"]
    EM --> F["Métricas financeiras"]
    F --> R["status = ready, corpus_version + 1"]
```

A requisição HTTP termina em `202 Accepted` logo após gravar o arquivo e enfileirar o job. O processamento pesado roda no worker; a interface acompanha `GET /jobs/{id}` (etapa e progresso).

## Extração por formato

| Formato | Biblioteca | Página | Observações |
|---|---|---|---|
| PDF | PyMuPDF | Número físico (1, 2, 3…) e rótulo impresso quando existe | Blocos de texto com tamanho de fonte e negrito; tabelas com `find_tables()`; OCR com Tesseract quando a página tem imagem e menos de 50 caracteres |
| DOCX | python-docx | `null` (DOCX não tem página fixa) | Estilos `Heading N`/`Title` viram títulos; tabelas viram Markdown na ordem do documento |
| TXT | decodificação + charset-normalizer | `null` | Títulos por convenção: `# Markdown`, LINHA EM MAIÚSCULAS, numeração "2.1 Título" |

O FinSight **nunca inventa número de página**: quando o formato não tem páginas, a citação aponta a seção e o trecho, e a interface diz "no page".

### Títulos a partir da tipografia (PDF)

O extrator calcula o tamanho de fonte mediano do corpo do documento. Um bloco curto, sem ponto final, com fonte ≥ 1,18× o corpo (ou negrito) vira título; ≥ 1,5× é nível 1. Esses títulos alimentam o `section_path` de cada chunk (ex.: `Management Discussion and Analysis`).

### Tabelas

Cada tabela detectada vira Markdown e um bloco próprio. O texto curto logo acima dela (até 40 pt) é anexado como legenda — é ali que relatórios dizem "(in USD millions)", informação necessária para a escala dos valores.

## Limpeza

- Remove linhas curtas que se repetem em 50% ou mais das páginas (cabeçalho e rodapé) e números de página soltos.
- Normaliza Unicode (NFKC), remove hífen de quebra de linha ("reve-\nnue" → "revenue") e espaços duplicados.
- Junta quebras de linha simples dentro de parágrafos (artefato de layout do PDF).

## Metadados

`app/ingestion/metadata.py` infere empresa, tipo, ano fiscal, período e moeda, nesta ordem de prioridade:

1. **O que o usuário informou no upload** sempre vence.
2. **Título do PDF e nome do arquivo** (`northwind_annual_report_2023.pdf`).
3. **Início do texto** (primeiros 15 mil caracteres).

A prioridade do título existe por um erro real encontrado durante o desenvolvimento: o relatório anual de 2023 menciona "renewal in the first quarter of 2024", e a versão inicial classificava o documento como "Q1 2024". O teste `test_metadata_prefers_title_over_body_periods` cobre o caso.

## Idempotência e falhas

- Cada versão é processada por um job com `idempotency_key`. Rodar de novo apaga e regrava páginas, chunks, embeddings e métricas daquela versão — nunca duplica.
- Erros permanentes (PDF criptografado, sem texto, formato inválido) marcam o job como `failed` com `error_code`, sem novas tentativas.
- Erros transitórios (banco indisponível, provedor de embeddings fora do ar) são repetidos até 3 vezes com espera exponencial (10 s, 20 s, 40 s).
- `POST /documents/{id}/reprocess` cria um novo job para a versão atual.
- Upload do mesmo arquivo na mesma organização retorna `409` com o id do documento existente (hash SHA-256).

## Onde está no código

| Arquivo | Responsabilidade |
|---|---|
| `app/ingestion/validation.py` | Assinatura binária, tamanho, nome seguro |
| `app/ingestion/extractors/pdf.py`, `docx.py`, `txt.py` | Extração por formato |
| `app/ingestion/cleaning.py` | Limpeza e `section_path` |
| `app/ingestion/metadata.py` | Inferência de metadados |
| `app/ingestion/injection.py` | Sinais de prompt injection |
| `app/ingestion/pipeline.py` | Orquestração, idempotência, estados |
| `app/workers/tasks.py` | Task Celery e política de retry |

## Limitações

- OCR exige Tesseract instalado (presente na imagem Docker do worker). Sem ele, páginas escaneadas geram um aviso e ficam sem texto.
- Tabelas sem linhas de grade podem não ser detectadas pelo PyMuPDF; nesse caso o texto entra como parágrafo.
- Layouts muito complexos (várias colunas com caixas laterais) podem sair fora de ordem; o extrator `Unstructured` pode ser plugado no mesmo protocolo ([ADR-0010](decisions/0010-extractors-pymupdf-first.md)).
