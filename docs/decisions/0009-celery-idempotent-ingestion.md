# ADR-0009: Celery com ingestão idempotente e rastreada por etapa

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

Documentos grandes levam minutos para processar; workers podem cair no meio de uma tarefa; retries não podem duplicar chunks.

## Decisão

Celery (broker Redis) com `acks_late`, retries com backoff exponencial limitado para erros transitórios e uma linha de job bloqueada com `SELECT ... FOR UPDATE SKIP LOCKED`. Os jobs são identificados por `(version_id, pipeline_version)`; cada execução substitui os dados derivados da versão em uma única transação.

## Consequências

- **Pró:** Retries e reprocessamento seguros; progresso por etapa na UI.
- **Contra:** Escritas com substituição total são mais pesadas que atualizações incrementais (aceitável na granularidade de documento).
