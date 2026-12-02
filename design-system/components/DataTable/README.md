# DataTable

A visão em lista de produtos, movimentações e fornecedores: um card com cabeçalho opcional e uma tabela de largura total.

## Anatomia
- `.table-card` + `.table-header` — variante com título: `radius-10`, `shadow-card-soft`, cabeçalho `space-20` `space-24` com h3 `card-title` e subtítulo `caption`.
- `.table-container` — variante simples: `radius-12`, `shadow-card`, rolagem horizontal.
- `th` — estilo `table-head`, CAIXA ALTA, `text-secondary` sobre `surface-muted`.
- `td` — `body`, padding `space-15`, divisória `border-default`; hover da linha `surface-muted`.
- `.num` — alinha à direita com algarismos tabulares (estoque, quantidades, valores).
- `.empty-state` — mensagem quando não há registros.

## Boas práticas
- Primeira coluna = nome com `.product-link` para a página de detalhe.
- Coluna Status com um Badge; última coluna com `.table-actions` (Editar + Excluir).
- Números sempre em `.num`. Sem registros: use `.empty-state` com título e uma frase ("Nenhum produto cadastrado").

## O consumidor fornece
Cabeçalhos, linhas, ações por linha e o estado vazio.
