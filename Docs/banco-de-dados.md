# Banco de dados do Smart Stock Manager

## 1. Onde fica

| Ambiente | Banco | Configuração |
| --- | --- | --- |
| Local / demonstração | SQLite (`ai/data/smart_stock.db`, modo WAL) | padrão, nada a configurar |
| Docker Compose / empresa | PostgreSQL 16 | `DATABASE_URL=postgresql://...` |
| Serviço Java (opcional) | Oracle | perfil `oracle` do Spring |

O mesmo código Python fala com SQLite e PostgreSQL (`app/database/conexao.py` traduz os detalhes).
Os dados iniciais vêm de `ai/data/smart_stock_manager_1000.sql`: 150 produtos, 15 fornecedores e 1.000 movimentações.

> `banco.sql`, na raiz, é o primeiro esquema do projeto, pensado para SQL Server. Fica como histórico.

## 2. Migrations

As alterações de estrutura ficam em `ai/app/database/migracoes.py` e são aplicadas sozinhas na primeira conexão.
A tabela `schema_migrations` guarda o que já rodou. No PostgreSQL uma trava (*advisory lock*) impede que dois
serviços migrem ao mesmo tempo.

| Versão | O que cria |
| --- | --- |
| 001 | Esquema original + dados de exemplo |
| 002 | `usuarios`, `pedidos_compra`, `itens_pedido` |
| 003 | `auditoria`, campos de segurança dos usuários, `conversas`, `mensagens_ia` |
| 004 | `produto_imagens` (fotos dos produtos) |

## 3. Tabelas

| Tabela | Para quê | Campos principais |
| --- | --- | --- |
| `produtos` | Catálogo e saldo | `sku` (PK), `produto`, `categoria`, `unidade`, `id_fornecedor_padrao`, `estoque_atual`, `estoque_minimo`, `estoque_maximo`, `custo_unitario_brl`, `preco_venda_brl` |
| `fornecedores` | Parceiros de compra | `id_fornecedor` (PK), `razao_social`, `cnpj`, contato, `lead_time_dias` |
| `movimentacoes` | Toda entrada, saída, devolução e ajuste | `id_movimentacao`, `data_hora`, `tipo_movimentacao`, `sku`, `quantidade` (com sinal), valores, documento, responsável |
| `pedidos_compra` | Cabeçalho dos pedidos | `id_pedido`, `id_fornecedor`, `status` (Aberto, Enviado, Recebido, Cancelado), datas e responsáveis |
| `itens_pedido` | Itens de cada pedido | `id_pedido`, `sku`, `quantidade`, `custo_unitario_brl` |
| `usuarios` | Acesso | `email`, `senha_hash`, `perfil`, `ativo`, `tentativas_falhas`, `bloqueado_ate`, `deve_trocar_senha`, `versao_token` |
| `auditoria` | Quem alterou o quê | `data_hora`, `usuario`, `acao`, `entidade`, `chave`, `antes`, `depois` (JSON), `ip`, `servico` |
| `produto_imagens` | Foto de cada produto | `sku` (PK, apaga junto com o produto), `imagem` e `miniatura` (WebP em base64), `largura`, `altura`, `versao` |
| `conversas`, `mensagens_ia` | Histórico do Smart AI por usuário | título, contexto, pergunta, resposta |

Visões: `vw_alertas_estoque` (itens abaixo do mínimo com sugestão de compra) e `vw_dashboard_kpis`.

## 4. Relacionamentos

```text
fornecedores 1 ──< produtos 1 ──< movimentacoes
fornecedores 1 ──< pedidos_compra 1 ──< itens_pedido >── 1 produtos
usuarios     1 ──< conversas 1 ──< mensagens_ia
usuarios     1 ──< auditoria
```

## 5. Regras que o banco garante

- O saldo (`estoque_atual`) só muda por movimentação; ajustes manuais viram "Ajuste de Inventário".
- Saídas não deixam o estoque negativo.
- Receber um pedido gera uma "Entrada (Compra)" para cada item, na mesma transação.
- Produtos com histórico não são apagados (a movimentação aponta para eles).

## 6. Backup

- Local: cópia diária automática em `ai/backups/` (guarda 14) e botão em **Minha conta**.
- Docker: serviço `backup` faz `pg_dump` todo dia (`monitoramento/backup.sh`).
- Para recriar do zero: `python ai/server.py --reset-db`.
