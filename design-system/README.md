O Smart Stock Manager é um sistema de gestão e análise de estoque: produtos, fornecedores, entradas e saídas, alertas de estoque baixo e um dashboard de indicadores. A interface é uma barra lateral escura ao lado de uma área de trabalho clara feita de cards; um único azul conduz as ações e verde, âmbar e vermelho ficam reservados para o status do estoque.

## Princípios

1. **Dados primeiro.** Números e status são o que o usuário procura: dê a eles o maior peso tipográfico (`stat-value`, `stock-value`) e deixe o resto em segundo plano (`text-secondary`).
2. **Um azul, uma ação.** `action-primary` marca a ação principal de cada tela e a página ativa. Não use o azul como decoração.
3. **Status sempre com palavra.** Cor nunca é a única pista: todo badge, alerta e gráfico de status mostra também o texto (Normal, Atenção, Estoque baixo).
4. **Calmo e legível.** Superfícies brancas, bordas finas, sombras suaves. Todo par de texto atende WCAG AA nos dois temas.

## Tom de voz

- Escreva a interface em português do Brasil. O nome do produto fica em inglês: "Smart Stock Manager" (na barra lateral, "Smart Stock" sobre "Management System").
- Fale direto com o usuário, no imperativo ou em frases neutras: "Acompanhe os principais indicadores do seu estoque.", "Registre uma entrada ou saída de estoque.", "Acesse sua conta".
- Primeira letra maiúscula só no início ("Visão geral do estoque", "Nova movimentação"). Caixa alta apenas nos cabeçalhos de tabela, via CSS.
- Ações que criam algo começam com "+ ": "+ Nova movimentação", "+ Novo produto". Botões usam verbos: Entrar, Salvar, Editar, Excluir, Registrar.
- Palavras fixas de status: **Normal**, **Atenção**, **Estoque baixo**; movimentações: **Entrada** e **Saída**.
- Breadcrumb: "Sistema / <Página>". Números e datas no padrão brasileiro: 1.240 · R$ 289,90 · 17/11/2026.
- Erros dizem como corrigir: "Informe uma quantidade maior que zero."

## Cores

Use sempre os **tokens semânticos** (`surface-*`, `text-*`, `action-*`, `status-*`…). Eles mudam com o tema; a paleta (`gray-*`, `blue-*`…) é só a matéria-prima.

| Papel | Token | Claro | Escuro |
| --- | --- | --- | --- |
| Fundo da página | `surface-page` | #f5f6f8 | #0b1220 |
| Cards, tabelas, modal | `surface-card` | #ffffff | #111827 |
| Cabeçalho de tabela, hover | `surface-muted` | #f9fafb | #1f2937 |
| Barra lateral | `surface-sidebar` | #111827 | #030712 |
| Títulos e números | `text-primary` | #111827 | #f9fafb |
| Texto corrido | `text-body` | #1f2937 | #e5e7eb |
| Texto secundário | `text-secondary` | #636b78 | #9ca3af |
| Ação principal | `action-primary` | #2563eb | #2563eb |
| Links | `text-link` | #2563eb | #60a5fa |
| Foco | `focus-ring` | #2563eb | #60a5fa |

- Coloque o conteúdo em `surface-card` sobre `surface-page`, contornado por `border-default` e elevado por `shadow-card` ou `shadow-card-soft`.
- Status: `status-normal-*`, `status-warning-*`, `status-low-*` — sempre o fundo `*-bg` com o texto `*-text` do mesmo status.
- Ações destrutivas: `danger-bg` / `danger-text`. Ações de apoio: `action-secondary-*`.
- Ícones dos StatCards: `tile-blue-*` produtos, `tile-green-*` itens em estoque, `tile-orange-*` estoque baixo, `tile-violet-*` movimentações.
- Gráficos (Chart.js): `chart-primary` para série única; `chart-normal`, `chart-warning`, `chart-low` para status; `chart-normal` / `chart-low` para Entradas / Saídas.
- Atrás de modais, `overlay`.

**Tema escuro:** defina `data-theme="dark"` no `<html>`. Todos os componentes já leem os tokens semânticos, então nada mais muda.

## Tipografia

- Uma família: `sans` (Arial). Sem fontes web — carrega instantaneamente em qualquer máquina. `mono` apenas para SKUs e códigos.
- Hierarquia: `page-title` 24px (Topbar) → `page-heading` 22px (cabeçalho da página) → `section-title` 20px (seções) → `card-title` 16px (cards) → `body` 14px → `caption` 13px → `table-head` 12px em caixa alta → `badge` 11px.
- Números: `stat-value` 28px nos StatCards, `stock-value` 42px na página do produto, sempre com algarismos tabulares (`font-variant-numeric: tabular-nums`) e alinhados à direita em tabelas.
- Pesos: 400 texto, 600 botões, rótulos e badges, 700 títulos e números.

## Espaçamento, raios e elevação

- Conteúdo com padding `space-30`; `space-30` entre seções; `space-25` abaixo do cabeçalho da página; `space-20` entre cards em grade.
- Cards com padding `space-22`–`space-24`; células de tabela `space-15`; campos de formulário separados por `space-8`.
- Raios crescem com o tamanho: `radius-6` botões compactos, `radius-7` campos, `radius-8` botões e itens de menu, `radius-10` ícones e cards de tabela, `radius-12` cards, `radius-14` modal, `radius-pill` badges, `radius-round` avatar.
- Elevação suave e neutra: `shadow-card`, `shadow-card-soft`, `shadow-login`, `shadow-modal`. Só o botão primário em hover ganha brilho azul (`shadow-button-hover`).
- Controles têm altura `control-height` (42px).

## Layout

- Estrutura do app: `Sidebar` fixa (`sidebar-width`) + `Topbar` (`topbar-height`) + área de conteúdo.
- Dashboard: fileira de quatro `StatCard`s → `DataTable` de produtos → grade de dois `ChartCard`s → `Alert`s da análise de estoque.
- Página do produto: cabeçalho com link "← Voltar" → `ProductSummary` → `DataTable` do histórico.
- Pontos de quebra: abaixo de 1100px, StatCards em 2 colunas; abaixo de 900px, barra lateral recolhida (`sidebar-width-collapsed`) e grades em 1 coluna; abaixo de 600px, barra lateral oculta e cabeçalhos empilhados.

## Estados e movimento

- Transições de 0.2s ease em cor, sombra e posição. Botões primários sobem 1px no hover e voltam ao pressionar.
- Foco de teclado: contorno de 2px `focus-ring` com 2px de afastamento em tudo que é interativo; campos usam borda `focus-ring` + `shadow-focus`.
- Desabilitado: 50% de opacidade e cursor `not-allowed`. Erro em campo: borda e mensagem em `danger-text`.
- Respeite `prefers-reduced-motion`: sem transições nem deslocamentos.

## Acessibilidade

- Contraste AA em todos os pares de texto, nos dois temas; bordas de campo e anel de foco ≥3:1.
- Status nunca só por cor (palavra + ponto/seta).
- Todo campo tem `<label>` ligado; erros com `aria-invalid` e `aria-describedby`.
- Modais com `role="dialog"`, `aria-modal` e título ligado; Esc fecha e o foco volta à origem.
- Página atual na navegação com `aria-current="page"`; glifos decorativos com `aria-hidden="true"`.

## Iconografia

- O app não usa biblioteca nem arquivos de ícone: são glifos Unicode na barra lateral (▦ Início, ▣ Produtos, ↕ Movimentações, ▤ Fornecedores, ◫ Relatórios, ⚙ Configurações) e nos StatCards (📦, ✓, ⚠, ↕), e emojis de círculo (🔴 🟠 🟢) nos títulos de alerta.
- Glifos herdam a cor do texto; dentro de quadrados tingidos usam `tile-*-fg`.
- Não há arquivo de logo: a marca é tipográfica — "Smart Stock" em `section-title`, branco sobre `surface-sidebar`.

## Componentes

| Grupo | Componentes |
| --- | --- |
| Ações | Button |
| Status | Badge, Alert |
| Dados | StatCard, DataTable, ChartCard, ProductSummary |
| Formulários | FormField |
| Navegação | Sidebar, Topbar |
| Sobreposições | Modal |
| Páginas | LoginCard |

São classes CSS de `components/bundle.css` sobre `tokens.css` — HTML puro, sem biblioteca JavaScript. Para usar no projeto: inclua `tokens.css` e depois `components/bundle.css`, e use as classes exatamente como as diretrizes de cada componente descrevem.

## Não sincronizado

- Repositório `Thais-Mainardes/Smart-IA` em `main@3040af8`, pasta `Frontend/`. O CSS do app não define variáveis, então os valores da paleta foram extraídos dos literais de `Frontend/css/style.css` e das cores de gráfico em `Frontend/js/app.js`; os nomes dos tokens são descritivos.
- Fontes: nenhuma (o app usa Arial do sistema). Logos e ícones: nenhum arquivo no repositório.
- Componentes: o front-end é HTML + CSS estático, não uma biblioteca, então nada foi compilado; as prévias são estáticas e estilizadas por `components/bundle.css`.
- Acréscimos intencionais em relação ao código: tokens semânticos e tema escuro; `gray-450`, `gray-550` e `red-700` para corrigir contrastes que ficavam abaixo do WCAG; alturas de linha; estados de foco, erro e desabilitado; `.btn-secondary`, `.field`, `.modal-footer`, `.empty-state`, `.num`; os estilos de formulário saíram dos IDs (`#product-form`, `#movement-form`, `#supplier-form`) para classes reutilizáveis.
