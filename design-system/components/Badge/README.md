# Badge

Etiquetas em pílula que mostram o status de estoque de um produto ou a direção de uma movimentação, dentro de células de tabela.

## Variantes
- **Status de estoque** — `.status` + `.status-normal` (Normal), `.status-warning` (Atenção, estoque ≤ 1,5 × mínimo) ou `.status-low` (Estoque baixo, estoque ≤ mínimo). Estilo `badge` (11px/600), ponto indicador na cor do texto.
- **Movimentação** — `.movement-entry` (Entrada) e `.movement-exit` (Saída), 12px/600.

Tokens: `status-*-bg` com `status-*-text` (≥6,4:1 nos dois temas), `radius-pill`, padding `space-5` `space-10`.

## Boas práticas
- Sempre mostre a palavra — verde e vermelho diferem principalmente pela matiz. Em movimentações, as setas ↑ / ↓ reforçam a direção.
- O status vem de `getProductStatus(product)` em `js/app.js`; não escolha a classe à mão.
- Use apenas as palavras fixas: Normal, Atenção, Estoque baixo, Entrada, Saída.

## O consumidor fornece
O texto e a classe correspondente ao status.
