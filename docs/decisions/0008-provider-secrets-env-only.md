# ADR-0008: As chaves de API dos providers ficam apenas no ambiente do servidor

- **Status:** Parcialmente substituído pelo [ADR-0011](0011-encrypted-provider-credentials.md) (chaves também podem ser salvas, cifradas, pela interface)
- **Data:** 2026-12-01

## Contexto

As configurações precisam permitir a escolha de providers, mas guardar no banco chaves de API digitadas pelo usuário traz riscos de gerenciamento, rotação e vazamento de chaves.

## Decisão

As chaves de API são lidas de variáveis de ambiente / Docker secrets, somente pelo backend. A UI de configurações escolhe entre providers e modelos configurados e mostra `configured: true/false`. As chaves nunca são retornadas por nenhum endpoint nem registradas em log.

## Consequências

- **Pró:** Superfície de ataque pequena; nada secreto chega ao navegador.
- **Contra:** Chaves por organização exigem um armazenamento de segredos criptografado no futuro (documentado como trabalho futuro).
