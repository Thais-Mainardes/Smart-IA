# ProductSummary

O topo da página de detalhe do produto: um card com os dados cadastrais ao lado de um card com o estoque atual em destaque.

## Anatomia
- `.product-overview` — grade 2fr / 1fr, gap `space-20`; uma coluna abaixo de 900px.
- `.product-info-card` — `surface-card`, `radius-10`, `shadow-card-soft`, padding `space-24`; `.product-info-grid` em 2 colunas com rótulo (`small`, `text-secondary`) e valor (15px, `text-primary`).
- `.product-stock-card` — rótulo, número em `stock-value` (42px) e data de atualização.

## Boas práticas
- Valores em formato brasileiro (R$ 289,90; 17/11/2026).
- Combine com um Badge de status perto do título da página e com a DataTable de histórico abaixo.

## O consumidor fornece
Os pares rótulo/valor, o estoque atual e a data.
