# StatCard

Bloco de indicador do dashboard: um ícone em quadrado tingido ao lado de um título curto e um número grande.

## Anatomia
- `.dashboard-card` — `surface-card`, borda 1px `border-default`, `radius-12`, `shadow-card`, padding `space-22`, gap `space-15`.
- `.card-icon` — 46 × 46, `radius-10`, glifo 20px; cores `.blue`, `.green`, `.orange`, `.purple` (tokens `tile-*-bg` / `tile-*-fg`).
- `.card-title` — `caption` em `text-secondary`; `strong` — `stat-value` (28px) em `text-primary`, algarismos tabulares.

## Layout
Quatro por linha em `.dashboard-cards` (gap `space-20`); 2 colunas abaixo de 1100px, 1 abaixo de 600px.

## Boas práticas
- Cor por significado, como no app: azul = produtos, verde = itens em estoque, laranja = estoque baixo, roxo = movimentações.
- O ícone é decorativo (`aria-hidden="true"`); o título carrega o sentido.
- Formate números no padrão brasileiro (1.240). Mostre 0, nunca um traço, enquanto carrega.

## O consumidor fornece
Glifo, classe de cor, título e número.
