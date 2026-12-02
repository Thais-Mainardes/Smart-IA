# Changelog

Mudanças relevantes do projeto. Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e versões em [SemVer](https://semver.org/lang/pt-BR/).

## [2.0.0] — 2026-12-01

### Adicionado
- Busca global com `Ctrl + K` (produtos, fornecedores, pedidos, ações e telas).
- Central de notificações: sem estoque, compras e pedidos atrasados, recebimentos, saídas fora do padrão e bloqueios de login.
- Exportação e importação de produtos por Excel/CSV, com prévia e validação linha a linha (nada é gravado se houver erro).
- Painel do fornecedor: entregas no prazo, prazo real × cadastrado, produtos, pedidos e histórico de compras.
- Modo demonstração (`MODO_DEMO`) e `render.yaml` para publicar uma versão online.
- Testes de ponta a ponta com Playwright e cobertura de testes no CI.
- LICENSE, CONTRIBUTING, SECURITY, modelos de issue e PR, Dependabot.

### Alterado
- O Smart AI passou para o atalho `Ctrl + J` (o `Ctrl + K` agora é a busca).
- Documentação de arquitetura, banco e desenvolvimento reescrita; novas decisões (ADR-002 a ADR-006).

## [1.3.0]

### Adicionado
- Layout mais limpo: menu lateral com ícones, tabelas leves, ações que aparecem ao passar o mouse.

## [1.2.0]

### Adicionado
- PostgreSQL com migrations versionadas, backup automático.
- Auditoria completa (quem, quando, antes e depois) nos três serviços.
- Segurança: bloqueio após tentativas erradas, política de senha, troca obrigatória, redefinição por e-mail, administração de usuários, CSP.
- LGPD: página de privacidade e anonimização. Conversas do Smart AI salvas no banco.
- Swagger (`/api/docs`), métricas Prometheus e dashboard Grafana.

## [1.1.0]

### Adicionado
- Microsserviços: compras em Java (Spring Boot) e cadastros em C# (ASP.NET Core), gateway Nginx e JWT compartilhado.
- Docker Compose e GitHub Actions.
- `INICIAR.bat`: o sistema sobe com dois cliques.

## [1.0.0]

### Adicionado
- Dashboard, produtos, movimentações, fornecedores, compras e relatórios.
- Smart AI (motor local + OpenAI com function calling).
- Previsão de demanda, ponto de pedido e pedidos de compra com PDF e Excel.
- Login com perfis admin e operador.
