import pytest

from app.database import stock_db


@pytest.fixture
def conexao(tmp_path):
    caminho = stock_db.criar_banco(tmp_path / "teste.db")
    conexao = stock_db.conectar(caminho)
    yield conexao
    conexao.close()


def test_carrega_o_script_sql(conexao):
    assert len(stock_db.listar_fornecedores(conexao)) == 15
    assert len(stock_db.listar_produtos(conexao)) == 150
    assert len(stock_db.listar_movimentacoes(conexao)) == 1000


def test_views_funcionam_no_sqlite(conexao):
    kpis = stock_db.kpis(conexao)

    assert kpis["total_skus"] == 150
    assert kpis["skus_status_verde"] + kpis["skus_status_ambar"] + kpis["skus_status_vermelho"] == 150
    assert len(stock_db.alertas(conexao)) == kpis["skus_status_ambar"] + kpis["skus_status_vermelho"]


def test_status_calculado_bate_com_o_do_banco(conexao):
    for produto in stock_db.listar_produtos(conexao):
        esperado = stock_db.status_estoque(produto["estoque_atual"], produto["estoque_minimo"])
        assert produto["status_estoque"].split(" ")[0] == esperado.split(" ")[0]


def test_saida_baixa_o_estoque_e_registra_valor(conexao):
    antes = stock_db.buscar_produto(conexao, "SKU-1001")

    mov = stock_db.registrar_movimentacao(conexao, {
        "sku": "SKU-1001", "tipo_movimentacao": "Saída (Venda)", "quantidade": 5,
        "documento_ref": "PED-1", "responsavel": "Thais"
    })
    depois = stock_db.buscar_produto(conexao, "SKU-1001")

    assert mov["quantidade"] == -5
    assert mov["valor_total_brl"] == round(5 * antes["preco_venda_brl"], 2)
    assert depois["estoque_atual"] == antes["estoque_atual"] - 5
    assert mov["id_movimentacao"] == "MOV-01001"


def test_saida_maior_que_o_estoque_e_recusada(conexao):
    with pytest.raises(stock_db.ErroDeNegocio, match="Estoque insuficiente"):
        stock_db.registrar_movimentacao(conexao, {
            "sku": "SKU-1010", "tipo_movimentacao": "Saída (Venda)", "quantidade": 999
        })


def test_entrada_acima_do_maximo_e_recusada(conexao):
    with pytest.raises(stock_db.ErroDeNegocio, match="estoque máximo"):
        stock_db.registrar_movimentacao(conexao, {
            "sku": "SKU-1010", "tipo_movimentacao": "Entrada (Compra)", "quantidade": 500
        })


def test_entrada_atualiza_status(conexao):
    stock_db.registrar_movimentacao(conexao, {
        "sku": "SKU-1010", "tipo_movimentacao": "Entrada (Compra)", "quantidade": 40
    })
    produto = stock_db.buscar_produto(conexao, "SKU-1010")

    assert produto["estoque_atual"] == 41
    assert produto["status"] == "normal"
    assert produto["status_estoque"] == "Verde (Normal)"


def test_criar_produto_com_estoque_inicial_gera_ajuste(conexao):
    produto = stock_db.criar_produto(conexao, {
        "produto": "Mouse Pad", "categoria": "Eletrônicos & TI", "unidade": "UN",
        "id_fornecedor_padrao": "FOR-001", "estoque_atual": 12, "estoque_minimo": 5,
        "estoque_maximo": 50, "custo_unitario_brl": "9,90", "preco_venda_brl": 19.9
    })
    historico = stock_db.listar_movimentacoes(conexao, sku=produto["sku"])

    assert produto["sku"] == "SKU-1151"
    assert produto["estoque_atual"] == 12
    assert historico[0]["tipo_movimentacao"] == "Ajuste (Inventário)"
    assert historico[0]["quantidade"] == 12


def test_editar_estoque_gera_ajuste_com_a_diferenca(conexao):
    atual = stock_db.buscar_produto(conexao, "SKU-1001")
    dados = {**atual, "estoque_atual": atual["estoque_atual"] - 3}

    stock_db.atualizar_produto(conexao, "SKU-1001", dados)
    ultimo = stock_db.listar_movimentacoes(conexao, sku="SKU-1001")[0]

    assert ultimo["tipo_movimentacao"] == "Ajuste (Inventário)"
    assert ultimo["quantidade"] == -3


def test_nao_exclui_produto_com_historico(conexao):
    with pytest.raises(stock_db.ErroDeNegocio) as erro:
        stock_db.excluir_produto(conexao, "SKU-1001")

    assert erro.value.status == 409


def test_exclui_produto_sem_historico(conexao):
    produto = stock_db.criar_produto(conexao, {
        "produto": "Teste", "categoria": "X", "unidade": "UN", "id_fornecedor_padrao": "FOR-001",
        "estoque_atual": 0, "estoque_minimo": 1, "estoque_maximo": 2,
        "custo_unitario_brl": 1, "preco_venda_brl": 2
    })

    assert stock_db.excluir_produto(conexao, produto["sku"])


def test_validacoes_de_produto(conexao):
    base = {"produto": "X", "categoria": "Y", "unidade": "UN", "id_fornecedor_padrao": "FOR-001",
            "estoque_atual": 0, "estoque_minimo": 10, "estoque_maximo": 5,
            "custo_unitario_brl": 1, "preco_venda_brl": 2}

    with pytest.raises(stock_db.ErroDeNegocio, match="máximo"):
        stock_db.criar_produto(conexao, base)

    with pytest.raises(stock_db.ErroDeNegocio, match="Fornecedor"):
        stock_db.criar_produto(conexao, {**base, "estoque_maximo": 50, "id_fornecedor_padrao": "FOR-999"})


def test_criar_fornecedor(conexao):
    fornecedor = stock_db.criar_fornecedor(conexao, {
        "razao_social": "Nova Ltda", "cnpj": "99.888.777/0001-66", "email": "a@b.com"
    })

    assert fornecedor["id_fornecedor"] == "FOR-016"

    with pytest.raises(stock_db.ErroDeNegocio, match="CNPJ"):
        stock_db.criar_fornecedor(conexao, {"razao_social": "Outra", "cnpj": "99.888.777/0001-66"})


# ---------- Migrations e backup ----------

def test_migrations_ficam_registradas_e_nao_rodam_de_novo(tmp_path):
    from app.database import migracoes

    conexao = stock_db.conectar(tmp_path / "novo.db")
    assert migracoes.aplicadas(conexao) == {v for v, *_ in migracoes.MIGRACOES}
    assert migracoes.migrar(conexao) == []
    conexao.close()


def test_banco_antigo_recebe_baseline_e_so_as_migrations_novas(tmp_path):
    import os
    if os.getenv("PG_TESTE_URL"):
        pytest.skip("cenário de banco SQLite antigo")
    from app.database import migracoes
    from app.database.conexao import abrir_sqlite

    # Banco no formato anterior às migrations: tabelas do script + usuários/pedidos, sem schema_migrations
    caminho = tmp_path / "antigo.db"
    bruta = abrir_sqlite(caminho)
    bruta.executescript(migracoes._m001(bruta))
    bruta.executescript(migracoes._m002(bruta))
    from werkzeug.security import generate_password_hash
    bruta.execute("INSERT INTO usuarios (nome, email, senha_hash, perfil, criado_em) VALUES ('Administrador', 'admin@smartstock.com', ?, 'admin', '2026-11-01 10:00:00')",
                  (generate_password_hash("123456"),))
    bruta.execute("UPDATE produtos SET estoque_atual = 777 WHERE sku = 'SKU-1001'")
    bruta.commit()
    bruta.close()

    conexao = stock_db.conectar(caminho)
    registros = dict(conexao.execute("SELECT versao, descricao FROM schema_migrations").fetchall())
    assert registros["001"].endswith("(baseline)") and registros["002"].endswith("(baseline)")
    assert not registros["003"].endswith("(baseline)")
    # Os dados existentes foram mantidos
    assert stock_db.buscar_produto(conexao, "SKU-1001")["estoque_atual"] == 777
    # e quem ainda usa a senha de demonstração precisa trocá-la
    assert conexao.execute("SELECT deve_trocar_senha FROM usuarios WHERE email = 'admin@smartstock.com'").fetchone()[0] == 1
    conexao.close()


def test_backup_do_sqlite_mantem_so_os_mais_recentes(tmp_path):
    from app.database import backup

    banco = stock_db.criar_banco(tmp_path / "teste.db")
    if str(banco).startswith("postgres"):
        pytest.skip("backup do PostgreSQL usa pg_dump")
    pasta = tmp_path / "backups"
    for _ in range(3):
        arquivo = backup.fazer_backup(banco, pasta, manter=2)
        import time
        time.sleep(1.1)

    assert len(backup.listar(pasta)) == 2
    import sqlite3
    copia = sqlite3.connect(arquivo)
    assert copia.execute("SELECT COUNT(*) FROM produtos").fetchone()[0] == 150
    copia.close()
