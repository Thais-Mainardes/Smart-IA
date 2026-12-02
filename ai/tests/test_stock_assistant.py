from datetime import date

from app.core.stock_analysis import (
    gerar_insights,
    normalizar_movimentacoes,
    normalizar_produtos,
    resumo_estoque
)
from app.core.stock_assistant import responder_estoque


HOJE = date(2026, 11, 17)

PRODUTOS = [
    {"code": "P001", "name": "Notebook", "category": "Eletrônicos", "stock": 15, "minimumStock": 5},
    {"code": "P002", "name": "Mouse", "category": "Periféricos", "stock": 3, "minimumStock": 5},
    {"code": "P003", "name": "Teclado", "category": "Periféricos", "stock": 10, "minimumStock": 5},
    {"code": "P004", "name": "Monitor", "category": "Eletrônicos", "stock": 2, "minimumStock": 3}
]

MOVIMENTACOES = [
    {"date": "01/10/2026", "productCode": "P002", "product": "Mouse", "type": "Saída", "quantity": 9},
    {"date": "10/11/2026", "productCode": "P001", "product": "Notebook", "type": "Entrada", "quantity": 10},
    {"date": "12/11/2026", "productCode": "P001", "product": "Notebook", "type": "Saída", "quantity": 18},
    {"date": "data inválida", "productCode": "P001", "product": "Notebook", "type": "Saída", "quantity": 1}
]


def responder(pergunta):
    return responder_estoque(pergunta, PRODUTOS, MOVIMENTACOES, hoje=HOJE)


def test_reposicao_lista_produtos_baixos_com_sugestao():
    resposta = responder("O que preciso repor?")

    assert "Mouse" in resposta and "comprar 7" in resposta
    assert "Monitor" in resposta and "comprar 4" in resposta
    assert "Notebook" not in resposta


def test_produto_citado_pelo_nome_sem_acento_e_caixa():
    resposta = responder("quantos TECLADO eu tenho?")

    assert "Teclado (P003) tem 10" in resposta
    assert "Normal" in resposta


def test_previsao_de_ruptura_usa_saidas_recentes():
    resposta = responder("quando o notebook vai acabar?")

    # 18 saídas em 90 dias = 0,2/dia → 15 / 0,2 = 75 dias
    assert "75 dia" in resposta


def test_resumo_geral():
    resposta = responder("me dá um resumo do estoque")

    assert "30 itens em 4 produtos" in resposta
    assert "2 com estoque baixo" in resposta


def test_categorias():
    resposta = responder("estoque por categoria")

    assert "Eletrônicos: 17" in resposta
    assert "Periféricos: 13" in resposta


def test_pergunta_geral_usa_assistente_original():
    assert responder("oi") == "Olá! Como posso ajudar você?"


def test_sem_produtos_usa_assistente_original():
    assert responder_estoque("obrigada", [], []) == "Por nada! Estou aqui para ajudar."


def test_movimentacao_invalida_e_ignorada():
    assert len(normalizar_movimentacoes(MOVIMENTACOES)) == 3


def test_resumo_calcula_status_e_reposicao():
    resumo = resumo_estoque(
        normalizar_produtos(PRODUTOS),
        normalizar_movimentacoes(MOVIMENTACOES),
        HOJE
    )
    mouse = next(p for p in resumo["produtos"] if p["nome"] == "Mouse")

    assert mouse["status"] == "Estoque baixo"
    assert resumo["produtos"][3]["status"] == "Estoque baixo"
    assert mouse["reposicao"] == 7
    assert resumo["entradas_ano"] == 10
    assert resumo["saidas_ano"] == 27


def test_insights():
    insights = gerar_insights(
        normalizar_produtos(PRODUTOS),
        normalizar_movimentacoes(MOVIMENTACOES),
        HOJE
    )

    assert len(insights) == 3
    assert insights[0]["titulo"] == "Reposição urgente"
    assert insights[1]["titulo"] == "Próxima ruptura"
    assert "Notebook" in insights[1]["texto"]


def test_status_critico_ate_35_por_cento_do_minimo():
    produtos = [{"code": "X", "name": "Cabo", "category": "Redes", "stock": 3, "minimumStock": 10}]
    resumo = resumo_estoque(normalizar_produtos(produtos), [], HOJE)

    assert resumo["produtos"][0]["status"] == "Crítico"


def test_reposicao_usa_estoque_maximo_quando_existe():
    produtos = [{"sku": "SKU-1", "produto": "Toner", "categoria": "Escritório",
                 "estoque_atual": 4, "estoque_minimo": 20, "estoque_maximo": 80, "unidade": "UN"}]
    resposta = responder_estoque("o que preciso repor?", produtos, [], hoje=HOJE)

    assert "Toner: 4 UN (mín. 20) → comprar 76" in resposta


def test_aceita_movimentacoes_no_formato_do_banco():
    movimentos = [
        {"data_hora": "2026-11-10 10:00:00", "tipo_movimentacao": "Saída (Venda)", "sku": "SKU-1",
         "produto": "Toner", "quantidade": -9},
        {"data_hora": "2026-11-11 10:00:00", "tipo_movimentacao": "Ajuste (Inventário)", "sku": "SKU-1",
         "produto": "Toner", "quantidade": 2}
    ]
    lista = normalizar_movimentacoes(movimentos)

    assert [(m["tipo"], m["quantidade"]) for m in lista] == [("Saída", 9), ("Entrada", 2)]
