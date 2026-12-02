# Alert

Blocos tingidos da análise de estoque do dashboard: listam produtos abaixo ou perto do mínimo, ou confirmam que o estoque está saudável.

## Variantes
- `.analysis-alert.low` — `status-low-*`, título "🔴 Estoque baixo", lista com estoque atual e mínimo.
- `.analysis-alert.warning` — `status-warning-*`, título "🟠 Atenção", produtos até 1,5 × o mínimo.
- `.analysis-alert.normal` — `status-normal-*`, título "🟢 Estoque saudável", uma frase.

Padding `space-15`, `radius-8`, lista `space-10` abaixo do título.

## Boas práticas
- Mostre `.low` e `.warning` juntos quando ambos se aplicam; `.normal` só quando nenhum se aplica.
- Use `role="alert"` apenas no alerta `.low` que surge após uma ação.
- Mantenha a palavra ao lado do emoji colorido.

## O consumidor fornece
Título e lista de produtos (renderizados por `js/app.js`).
