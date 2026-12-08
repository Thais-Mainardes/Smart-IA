# Changelog

Mudanças relevantes do projeto. Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e versões em [SemVer](https://semver.org/lang/pt-BR/).

## [2.2.0] — 2026-12-08

### Adicionado
- **Fotos dos produtos**: envio pela página do produto (botão, arrastar e soltar ou Ctrl + V) e pelo cadastro; no celular dá para tirar a foto na hora.
- O servidor valida a imagem, corrige a rotação de fotos de celular, remove metadados (GPS) e gera foto (até 900 px) e miniatura (200 px) em WebP.
- Fotos guardadas no banco (migration 004, tabela `produto_imagens`), iguais no SQLite, PostgreSQL, Docker e demonstração.
- Miniaturas na lista de produtos e na busca Ctrl + K; produto sem foto mostra o ícone da categoria com cor própria.
- Rotas `GET/PUT/DELETE /api/imagens/produtos/<sku>` com cache por versão e auditoria.

## [2.1.0] — 2026-12-08

### Adicionado
- **Celular**: barra superior compacta, menu inferior (Início, Produtos, Movimentar, Compras, Mais), menu completo em tela cheia, tabelas que viram cartões com rótulos, filtros recolhidos, modais em folha e Smart AI em tela cheia.
- **Para hoje** no dashboard: compras no prazo, dinheiro parado e entregas atrasadas (`GET /api/painel/hoje`).
- Ordenar por coluna em Produtos, Movimentações e Fornecedores (a escolha fica salva) e cabeçalho fixo nas tabelas.
- Carregamento com esqueleto e telas vazias com orientação e botão "Limpar filtros".
- Tour de primeiro acesso (também pela busca: "Ver o tour do sistema").
- Acessibilidade: foco visível, link "pular para o conteúdo", respeito a "reduzir movimento".
- Testes e2e de layout: nenhuma tela pode passar da largura do celular.

### Alterado
- Tema escuro refeito: superfícies em camadas e contraste melhor.
- Gráficos com o mesmo estilo em todas as telas (fontes, dicas, legendas).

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
