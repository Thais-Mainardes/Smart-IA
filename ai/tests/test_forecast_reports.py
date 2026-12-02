from datetime import date

from app.core import forecast, reports


HOJE = date(2026, 11, 30)

PRODUTOS = [
    {"sku": "A", "produto": "Alfa", "categoria": "X", "unidade": "UN", "id_fornecedor_padrao": "F1",
     "fornecedor": "Forn 1", "lead_time_dias": 5, "estoque_atual": 10, "estoque_minimo": 5,
     "estoque_maximo": 100, "custo_unitario_brl": 10.0},
    {"sku": "B", "produto": "Beta", "categoria": "Y", "unidade": "UN", "id_fornecedor_padrao": "F1",
     "fornecedor": "Forn 1", "lead_time_dias": 5, "estoque_atual": 50, "estoque_minimo": 5,
     "estoque_maximo": 60, "custo_unitario_brl": 1.0},
]


def _saida(dia, sku, quantidade):
    return {"id_movimentacao": f"M{dia}{sku}", "data_hora": f"2026-11-{dia:02d} 10:00:00",
            "tipo_movimentacao": "Saída (Venda)", "sku": sku, "produto": sku, "quantidade": -quantidade}


# 1 unidade de A por dia nos últimos 30 dias → 30 em 90 dias → 0,33/dia
MOVIMENTOS = [_saida(d, "A", 1) for d in range(1, 31)]


def test_demanda_e_ponto_de_pedido():
    item = next(i for i in forecast.prever(PRODUTOS, MOVIMENTOS, hoje=HOJE)["itens"] if i["sku"] == "A")

    assert item["demanda_diaria"] == 0.33
    assert item["cobertura_dias"] == 30.0
    assert item["ruptura_prevista"] == "2026-12-30"
    assert item["comprar_ate"] == "2026-12-25"
    assert item["situacao"] == "ok"


def test_estoque_abaixo_do_ponto_de_pedido_sugere_compra_ate_o_maximo():
    produtos = [{**PRODUTOS[0], "estoque_atual": 1}]
    item = forecast.prever(produtos, MOVIMENTOS, hoje=HOJE)["itens"][0]

    assert item["situacao"] == "comprar_agora"
    assert item["quantidade_sugerida"] == 99
    assert item["custo_sugerido_brl"] == 990.0


def test_sem_saidas_e_sem_giro():
    item = next(i for i in forecast.prever(PRODUTOS, MOVIMENTOS, hoje=HOJE)["itens"] if i["sku"] == "B")
    assert item["situacao"] == "sem_giro"
    assert item["quantidade_sugerida"] == 0


def test_anomalia_detecta_saida_fora_do_padrao():
    movimentos = MOVIMENTOS + [_saida(29, "A", 40)]
    encontradas = forecast.anomalias(movimentos, hoje=HOJE)

    assert len(encontradas) == 1
    assert encontradas[0]["quantidade"] == 40


def test_curva_abc():
    abc = reports.curva_abc(PRODUTOS, MOVIMENTOS)
    assert abc["itens"][0]["sku"] == "A"
    assert abc["itens"][0]["classe"] == "A"
    assert abc["itens"][1]["classe"] == "C"


def test_estoque_parado():
    parado = reports.estoque_parado(PRODUTOS, MOVIMENTOS, hoje=HOJE)
    assert [i["sku"] for i in parado["itens"]] == ["B"]
    assert parado["valor_parado_brl"] == 50.0


def test_giro():
    giro = reports.giro_por_categoria(PRODUTOS, MOVIMENTOS, hoje=HOJE)
    x = next(c for c in giro["categorias"] if c["categoria"] == "X")
    assert x["saidas_periodo_brl"] == 300.0
    assert x["cobertura_dias"] == 30
