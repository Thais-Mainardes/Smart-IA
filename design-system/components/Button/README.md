# Button

Botões de ação: o primário azul para a tarefa principal da tela, o secundário para ações de apoio e os botões compactos Editar / Excluir para linhas de tabela.

## Variantes
| Classe | Uso | Tokens |
| --- | --- | --- |
| `button`, `.btn`, `.btn-primary` | Ação principal (Entrar, Salvar, Registrar) | `action-primary`, `text-on-action`, `radius-8`, estilo `button` |
| `.primary-button` | A mesma ação num `<a>` (CTA do cabeçalho) | `radius-7` |
| `.btn-secondary` | Ação de apoio ao lado da principal (Exportar, Cancelar) | `action-secondary-bg`, `action-secondary-text` |
| `.edit-button` | Editar uma linha da tabela | `action-secondary-*`, `radius-6`, 13px |
| `.delete-button` | Excluir uma linha da tabela | `danger-bg`, `danger-text` |
| `.close-button` | Fechar modal (×) | `text-secondary`, hover `surface-muted` |

## Estados
- **Hover:** primário vai para `action-primary-hover`, sobe 1px e ganha `shadow-button-hover`; os tingidos escurecem o fundo.
- **Foco (teclado):** contorno de 2px `focus-ring` com 2px de afastamento.
- **Desabilitado:** atributo `disabled` → 50% de opacidade, sem hover.
- Altura padrão `control-height` (42px); compactos 34px.

## Boas práticas
- Um único botão primário por cabeçalho de página. Ações que criam algo começam com "+ " ("+ Novo produto").
- Rótulos curtos, verbo no infinitivo, em português: Entrar, Salvar, Editar, Excluir.
- Editar e Excluir ficam juntos em `.table-actions`, nessa ordem.
- Não use `.delete-button` fora de contexto destrutivo; peça confirmação antes de excluir.

## O consumidor fornece
O elemento (`<button>` ou `<a>`), o rótulo, o handler de clique e, se aplicável, `disabled`.
