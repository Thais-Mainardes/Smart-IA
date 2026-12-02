# ChartCard

Card que envolve um gráfico do Chart.js no dashboard (estoque por produto, status do estoque, entradas × saídas).

## Anatomia
- `.chart-card` — `surface-card`, borda `border-default`, `radius-12`, `shadow-card`, padding `space-24`.
- `h3` — `card-title`, `space-20` acima do gráfico.
- `.chart-container` — `chart-height` (320px) com o `<canvas>`.
- `.chart-legend` — legenda opcional em 12px `text-secondary`.
- Em `.charts`, dois por linha; `.chart-full` ocupa a linha inteira.

## Cores dos dados
`chart-primary` para série única; `chart-normal` / `chart-warning` / `chart-low` para Normal / Atenção / Estoque baixo; `chart-normal` / `chart-low` para Entradas / Saídas. Leia os valores de `getComputedStyle` para o Chart.js seguir o tema.

## Boas práticas
- Títulos dizem o que o gráfico mede, sem "Gráfico de…".
- Dê ao `<canvas>` um `aria-label` com os valores principais.

## O consumidor fornece
Título, o `<canvas>` e os dados.
