# Política de segurança

## Versões com suporte

| Versão | Suporte |
| --- | --- |
| 2.x | ✅ |
| < 2.0 | ❌ |

## Como reportar uma vulnerabilidade

**Não abra uma issue pública.** Use a aba **Security → Report a vulnerability** deste repositório
(relato privado do GitHub) com:

- o que você encontrou e o impacto;
- os passos para reproduzir;
- a versão ou o commit testado.

A resposta inicial sai em até 7 dias. Depois da correção, o crédito é dado no CHANGELOG (se você quiser).

## O que o projeto já faz

- Senhas com hash (scrypt), política mínima, bloqueio após tentativas erradas e troca obrigatória no primeiro acesso.
- Tokens JWT com versão: trocar a senha invalida as sessões antigas.
- Limite de requisições no login e na redefinição de senha.
- Cabeçalhos de segurança (CSP, X-Frame-Options, nosniff) e CORS restrito.
- Auditoria de todas as alterações; `/metrics` bloqueado no gateway.
- Segredos só em variáveis de ambiente (`.env`, que está no `.gitignore`).

## Ao publicar

- Gere uma `SECRET_KEY` forte: `python -c "import secrets; print(secrets.token_hex(32))"`.
- Troque as senhas iniciais e as do PostgreSQL e do Grafana.
- Use HTTPS na frente do gateway.
- Se uma chave (OpenAI, SMTP) vazar, **revogue na hora** no painel do fornecedor e gere outra.
