# Sidebar

A coluna escura fixa de navegação em todas as telas autenticadas: marca, links das seções e rodapé com a versão.

## Anatomia
- `.sidebar` — `sidebar-width` (240px), `surface-sidebar`; no app fica fixa à esquerda.
- `.sidebar-logo` — "Smart Stock" em `section-title` + "Management System" 11px `text-sidebar-muted`; divisória `border-sidebar`.
- `.menu-item` — glifo (20px) + `.menu-text`, padding `space-12` 14px, `radius-8`, texto `text-sidebar`. Hover `surface-sidebar-hover`; página atual `.active` + `aria-current="page"` em `action-primary`.
- `.sidebar-footer` — nome e versão, 12px `text-sidebar-muted`.

## Responsivo
Abaixo de 900px recolhe para `sidebar-width-collapsed` (70px, só ícones); abaixo de 600px some.

## Itens, nesta ordem
Início, Produtos, Movimentações, Fornecedores, Relatórios, Configurações.

## Boas práticas
- Marque sempre a página atual com `.active` e `aria-current="page"`.
- Glifos são decorativos (`aria-hidden="true"`); no modo recolhido, dê `title` ao link.

## O consumidor fornece
Os itens e qual está ativo.
