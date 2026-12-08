# Busca global, notificações, planilhas e painel do fornecedor.

import io

from openpyxl import load_workbook

from tests.test_api import app_teste, cliente, operador  # noqa: F401  (fixtures)


def test_busca_global_agrupa_resultados(cliente):
    grupos = {g["grupo"]: g["itens"] for g in cliente.get("/api/busca?q=mouse").get_json()}
    assert len(grupos["Produtos"]) == 3
    assert grupos["Produtos"][0]["url"].startswith("product.html?code=SKU-101")

    fornecedor = {g["grupo"]: g["itens"] for g in cliente.get("/api/busca?q=nexus").get_json()}
    assert fornecedor["Fornecedores"][0]["url"] == "fornecedor.html?id=FOR-014"

    vazia = {g["grupo"] for g in cliente.get("/api/busca?q=").get_json()}
    assert vazia == {"Ações", "Telas"}


def test_busca_esconde_o_que_o_operador_nao_pode(operador):
    titulos = [i["titulo"] for g in operador.get("/api/busca?q=").get_json() for i in g["itens"]]
    assert "Auditoria" not in titulos and "Adicionar produto" not in titulos


def test_notificacoes(cliente):
    avisos = cliente.get("/api/notificacoes").get_json()
    assert avisos[0]["nivel"] == "critico" and "sem estoque" in avisos[0]["titulo"]
    assert all({"id", "titulo", "texto", "url", "data"} <= set(a) for a in avisos)

    # Pedido recebido aparece como aviso
    cliente.post("/api/pedidos/gerar", json={"fornecedores": ["FOR-014"]})
    pedido = cliente.get("/api/pedidos").get_json()[0]["id_pedido"]
    cliente.post(f"/api/pedidos/{pedido}/receber")
    assert any(a["id"] == f"pedido_recebido:{pedido}" for a in cliente.get("/api/notificacoes").get_json())


def test_painel_do_fornecedor(cliente):
    cliente.post("/api/pedidos/gerar", json={"fornecedores": ["FOR-014"]})
    pedido = cliente.get("/api/pedidos").get_json()[0]["id_pedido"]
    cliente.post(f"/api/pedidos/{pedido}/enviar")
    cliente.post(f"/api/pedidos/{pedido}/receber")

    painel = cliente.get("/api/painel/fornecedores/FOR-014").get_json()
    assert painel["razao_social"] == "Nexus Redes e Telecom"
    assert len(painel["lista_produtos"]) == painel["produtos"]
    assert painel["indicadores"]["pedidos_recebidos"] == 1
    assert painel["indicadores"]["entregas_no_prazo_pct"] == 100.0
    assert cliente.get("/api/painel/fornecedores/FOR-999").status_code == 404


def test_exportar_e_reimportar_planilha(cliente):
    resposta = cliente.get("/api/planilhas/produtos.xlsx")
    planilha = load_workbook(io.BytesIO(resposta.data))["Produtos"]
    linhas = list(planilha.iter_rows(values_only=True))
    assert linhas[0][0] == "SKU" and len(linhas) == 151

    # Muda o custo de um produto e acrescenta um novo
    arquivo = load_workbook(io.BytesIO(resposta.data))
    aba = arquivo["Produtos"]
    aba["I2"] = 999.5
    aba.append(["", "Fita Adesiva 48mm", "Embalagens & Logística", "UN", "FOR-004", "C-01", 20, 100, 4.5, 7.9, 30])
    saida = io.BytesIO()
    arquivo.save(saida)

    def enviar(confirmar):
        return cliente.post("/api/planilhas/produtos" + ("?confirmar=1" if confirmar else ""),
                            data={"arquivo": (io.BytesIO(saida.getvalue()), "produtos.xlsx")},
                            content_type="multipart/form-data").get_json()

    previa = enviar(False)
    assert previa == {"criar": 1, "atualizar": 150, "erros": [], "gravado": False}
    assert cliente.get("/api/produtos/SKU-1001").get_json()["custo_unitario_brl"] == 680

    feito = enviar(True)
    assert feito["gravado"] is True
    assert cliente.get("/api/produtos/SKU-1001").get_json()["custo_unitario_brl"] == 999.5
    novo = cliente.get("/api/produtos/SKU-1151").get_json()
    assert novo["produto"] == "Fita Adesiva 48mm" and novo["estoque_atual"] == 30


def test_importar_csv_com_erros_nao_grava_nada(cliente):
    csv = ("Produto;Categoria;Unidade;Fornecedor;Estoque mínimo;Estoque máximo;Custo unitário;Preço de venda\n"
           "Caneta Gel;Escritório & Papelaria;UN;Nexus Redes e Telecom;10;50;2,50;4,90\n"
           "Produto Ruim;Escritório & Papelaria;XX;FOR-001;10;50;1;2\n"
           "Outro Ruim;Escritório & Papelaria;UN;FOR-001;50;10;1;2\n")
    resultado = cliente.post("/api/planilhas/produtos?confirmar=1",
                             data={"arquivo": (io.BytesIO(csv.encode("utf-8")), "produtos.csv")},
                             content_type="multipart/form-data").get_json()
    assert resultado["gravado"] is False and resultado["criar"] == 1
    assert [e["linha"] for e in resultado["erros"]] == [3, 4]
    assert "Unidade inválida" in resultado["erros"][0]["erro"]
    assert len(cliente.get("/api/produtos").get_json()) == 150


def test_operador_nao_importa(operador):
    resposta = operador.post("/api/planilhas/produtos", data={"arquivo": (io.BytesIO(b"x"), "a.csv")},
                             content_type="multipart/form-data")
    assert resposta.status_code == 403


def test_painel_de_hoje(cliente):
    hoje = cliente.get("/api/painel/hoje").get_json()
    assert hoje["comprar"]["sem_estoque"] == 4
    assert 0 < hoje["comprar"]["itens"] <= hoje["comprar"]["itens_total"]
    assert hoje["parado"]["produtos"] > 0 and 0 < hoje["parado"]["percentual"] < 100
    assert hoje["entregas"] == {"atrasadas": 0, "em_andamento": 0, "valor_em_andamento_brl": 0}

    cliente.post("/api/pedidos/gerar", json={"fornecedores": ["FOR-014"]})
    assert cliente.get("/api/painel/hoje").get_json()["entregas"]["em_andamento"] == 1
