# Modal

Diálogo centralizado sobre um véu escuro para criar ou editar registros (novo produto, nova movimentação, novo fornecedor).

## Anatomia
- `.modal` — véu `overlay` em tela cheia; oculto com o atributo `hidden` (o app usava `display: none` via script).
- `.modal-content` — `surface-card`, `modal-max-width` (500px), padding `space-30`, `radius-14`, borda `border-default`, `shadow-modal`.
- `.modal-header` — h2 + subtítulo `caption` à esquerda, `.close-button` à direita; `space-25` abaixo.
- Corpo — FormFields em `.form`.
- `.modal-footer` — Cancelar (`.btn-secondary`) e a ação primária, alinhados à direita.

## Acessibilidade
`role="dialog"`, `aria-modal="true"` e `aria-labelledby` no título. Ao abrir, foco no primeiro campo; Esc fecha; ao fechar, o foco volta ao botão que abriu.

## Boas práticas
- Uma tarefa por modal, título com a ação ("Nova movimentação").
- O botão primário repete a ação ("Registrar movimentação"), não "OK".

## O consumidor fornece
Título, subtítulo, campos e o handler de envio.
