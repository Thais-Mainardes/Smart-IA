# Topbar

O cabeçalho branco no topo da área de conteúdo: breadcrumb e título da página à esquerda, usuário logado à direita.

## Anatomia
- `.topbar` — `topbar-height` (80px), padding 0 `space-30`, `surface-card`, borda inferior `border-default`.
- `.breadcrumb` — "Sistema / <Página>", 13px/500, `text-secondary`.
- `h1` — `page-title` em `text-primary`.
- `.user-area` — `.user-avatar` (38px, `radius-round`, `action-primary`, inicial branca) + `.user-info` (nome e papel). O papel some abaixo de 600px.

## Boas práticas
- Um único `h1` por tela, igual ao item ativo da Sidebar.
- O breadcrumb sempre começa em "Sistema".

## O consumidor fornece
Caminho do breadcrumb, título da página e nome, papel e inicial do usuário.
