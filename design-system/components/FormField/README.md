# FormField

Campo de formulário: rótulo, controle (input, select ou textarea) e texto de ajuda ou erro.

## Anatomia
- `.field` — coluna com gap 6px; vários campos em `.form` (gap `space-8`).
- `label` — estilo `label` (13px/600) em `text-primary`, sempre ligado ao controle por `for`/`id`.
- Controle — `control-height` (42px), padding 11px, `surface-card`, borda `border-input` (≥3:1), `radius-7`.
- `.field-hint` — 12px `text-secondary`. `.field-error` — 12px/600 `danger-text`.

## Estados
- **Foco:** borda `focus-ring` + halo `shadow-focus`.
- **Erro:** `.is-invalid` no `.field` e `aria-invalid="true"` no controle; a mensagem substitui a dica e é ligada por `aria-describedby`.
- **Desabilitado:** fundo `surface-muted`, texto `text-secondary`.

## Boas práticas
- Rótulos curtos e visíveis; nunca use só o placeholder como rótulo.
- Mensagens de erro dizem como corrigir ("Informe uma quantidade maior que zero.").

## O consumidor fornece
Rótulo, tipo de controle, valor, dica e mensagem de erro.
