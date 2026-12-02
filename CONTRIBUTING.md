# Como contribuir

Obrigada pelo interesse! Sugestões, correções e melhorias são bem-vindas.

## Antes de começar

1. Abra uma *issue* descrevendo o problema ou a ideia (há modelos prontos).
2. Faça um fork e crie uma branch: `git checkout -b feat/minha-melhoria`.

## Rodando o projeto

Veja [Docs/desenvolvimento.md](Docs/desenvolvimento.md). Resumo:

```bash
cd ai
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python server.py
```

## Antes de abrir o pull request

- [ ] `python -m pytest -q` dentro de `ai/` passa.
- [ ] Mudou uma tela? Rode também `python -m pytest e2e -q`.
- [ ] Mudou o banco? Crie uma migration nova em `ai/app/database/migracoes.py`.
- [ ] Nenhum segredo (`.env`, chaves de API, senhas) no commit.
- [ ] Commits no formato `tipo: descrição` — `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.

## Estilo

- Código, mensagens e documentação em português.
- Nomes claros em vez de comentários óbvios.
- Erros para o usuário com `ErroDeNegocio("mensagem clara", status)`.
