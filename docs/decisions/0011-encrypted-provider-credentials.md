# ADR-0011: Chaves de API salvas pela interface, cifradas no banco

- **Status:** Aceito (substitui a parte "somente variáveis de ambiente" do [ADR-0008](0008-provider-secrets-env-only.md))
- **Data:** 2026-12-03

## Contexto

Exigir que a pessoa edite o `.env` e reinicie a API para conectar uma IA é um obstáculo para quem só quer usar o projeto. Ao mesmo tempo, guardar chave de API em texto claro no banco, ou devolvê-la ao navegador, seria um vazamento esperando acontecer.

## Decisão

- Administradores salvam a chave de cada provedor em **Configurações**; ela é guardada **cifrada** (Fernet) na tabela `org_credentials`, uma por organização e provedor. A chave de cifra vem de `FINSIGHT_CREDENTIALS_KEY` ou, se ausente, é derivada de `FINSIGHT_JWT_SECRET`.
- A API **nunca devolve a chave** em listagens: só se existe e os 4 últimos caracteres.
- Para ver a chave inteira, a pessoa precisa **confirmar a senha da conta** (`POST /settings/credentials/{provider}/reveal`). A rota exige papel de administrador, tem limite de tentativas, e toda tentativa (certa ou errada) vai para a auditoria. Na interface a chave volta a ficar oculta depois de 30 segundos.
- Ao chamar o provedor, a chave salva tem prioridade; as variáveis de ambiente continuam valendo como alternativa.
- Ollama não usa chave, só o endereço do servidor, que também pode ser salvo.

## Consequências

- **Pró:** conectar uma IA leva um minuto e não exige reiniciar nada; a chave não aparece em log, listagem, nem resposta de erro.
- **Contra:** quem tem acesso ao banco **e** ao `FINSIGHT_JWT_SECRET` (ou `FINSIGHT_CREDENTIALS_KEY`) consegue ler as chaves. Trocar esse segredo deixa as chaves salvas ilegíveis; é preciso salvá-las de novo. Em produção, defina `FINSIGHT_CREDENTIALS_KEY` à parte do segredo do JWT.
- Gerar uma chave Fernet: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
