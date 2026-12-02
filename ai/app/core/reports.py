# ==========================================
# SMART STOCK MANAGER
# Relatórios de gestão
# ==========================================
#
# Curva ABC  — produtos ordenados pelo valor consumido (saídas × custo);
#              A até 80% do valor acumulado, B até 95%, C o restante.
# Giro       — custo das saídas no período ÷ valor atual em estoque,
#              anualizado (vezes por ano).
# Cobertura  — por quantos dias o estoque atual dura no ritmo de saída.
# Parado     — produtos com estoque e sem nenhuma saída no período.

from datetime import timedelta

from app.core.forecast import _data, data_de_referencia


LIMITE_A = 0.80
LIMITE_B = 0.95


def _saidas(movimentacoes, inicio=None):
    for movimento in movimentacoes:
        if not str(movimento.get("tipo_movimentacao", "")).startswith("Saída"):
            continue
        dia = _data(movimento.get("data_hora"))
        if inicio is None or (dia and dia >= inicio):
            yield movimento


def curva_abc(produtos, movimentacoes):
    custo = {p["sku"]: float(p["custo_unitario_brl"]) for p in produtos}
    consumo = {p["sku"]: 0.0 for p in produtos}

    for movimento in _saidas(movimentacoes):
        if movimento["sku"] in consumo:
            consumo[movimento["sku"]] += abs(float(movimento["quantidade"])) * custo[movimento["sku"]]

    total = sum(consumo.values()) or 1.0
    ordenados = sorted(produtos, key=lambda p: -consumo[p["sku"]])

    acumulado = 0.0
    itens = []
    for posicao, produto in enumerate(ordenados, start=1):
        valor = consumo[produto["sku"]]
        acumulado += valor
        percentual_acumulado = acumulado / total

        if valor == 0:
            classe = "C"
        elif percentual_acumulado - valor / total < LIMITE_A:
            classe = "A"
        elif percentual_acumulado - valor / total < LIMITE_B:
            classe = "B"
        else:
            classe = "C"

        itens.append({
            "posicao": posicao,
            "sku": produto["sku"],
            "produto": produto["produto"],
            "categoria": produto["categoria"],
            "valor_consumido_brl": round(valor, 2),
            "percentual": round(valor / total * 100, 2),
            "percentual_acumulado": round(percentual_acumulado * 100, 2),
            "classe": classe
        })

    resumo = {}
    for classe in "ABC":
        grupo = [i for i in itens if i["classe"] == classe]
        resumo[classe] = {
            "produtos": len(grupo),
            "percentual_produtos": round(len(grupo) / max(len(itens), 1) * 100, 1),
            "valor_brl": round(sum(i["valor_consumido_brl"] for i in grupo), 2),
            "percentual_valor": round(sum(i["valor_consumido_brl"] for i in grupo) / total * 100, 1)
        }

    return {"itens": itens, "resumo": resumo, "valor_total_brl": round(total, 2)}


def giro_por_categoria(produtos, movimentacoes, hoje=None, janela_dias=90):
    referencia = data_de_referencia(movimentacoes, hoje)
    inicio = referencia - timedelta(days=janela_dias)
    custo = {p["sku"]: float(p["custo_unitario_brl"]) for p in produtos}
    categoria_de = {p["sku"]: p["categoria"] for p in produtos}

    categorias = {}
    for produto in produtos:
        dados = categorias.setdefault(produto["categoria"], {"estoque_brl": 0.0, "saidas_brl": 0.0, "produtos": 0})
        dados["estoque_brl"] += int(produto["estoque_atual"]) * float(produto["custo_unitario_brl"])
        dados["produtos"] += 1

    for movimento in _saidas(movimentacoes, inicio):
        if movimento["sku"] in categoria_de:
            categorias[categoria_de[movimento["sku"]]]["saidas_brl"] += abs(float(movimento["quantidade"])) * custo[movimento["sku"]]

    linhas = []
    for nome, dados in categorias.items():
        saida_diaria = dados["saidas_brl"] / janela_dias
        linhas.append({
            "categoria": nome,
            "produtos": dados["produtos"],
            "estoque_brl": round(dados["estoque_brl"], 2),
            "saidas_periodo_brl": round(dados["saidas_brl"], 2),
            "giro_anual": round((dados["saidas_brl"] / dados["estoque_brl"]) * (365 / janela_dias), 2) if dados["estoque_brl"] else None,
            "cobertura_dias": round(dados["estoque_brl"] / saida_diaria) if saida_diaria else None
        })

    linhas.sort(key=lambda l: -(l["giro_anual"] or 0))
    return {"janela_dias": janela_dias, "categorias": linhas}


def estoque_parado(produtos, movimentacoes, hoje=None, janela_dias=60):
    referencia = data_de_referencia(movimentacoes, hoje)
    inicio = referencia - timedelta(days=janela_dias)
    com_saida = {m["sku"] for m in _saidas(movimentacoes, inicio)}

    ultima_saida = {}
    for movimento in _saidas(movimentacoes):
        dia = _data(movimento.get("data_hora"))
        if dia and dia > ultima_saida.get(movimento["sku"], dia.min):
            ultima_saida[movimento["sku"]] = dia

    itens = []
    for produto in produtos:
        if produto["sku"] in com_saida or int(produto["estoque_atual"]) <= 0:
            continue
        valor = int(produto["estoque_atual"]) * float(produto["custo_unitario_brl"])
        ultima = ultima_saida.get(produto["sku"])
        itens.append({
            "sku": produto["sku"],
            "produto": produto["produto"],
            "categoria": produto["categoria"],
            "estoque_atual": int(produto["estoque_atual"]),
            "unidade": produto["unidade"],
            "valor_brl": round(valor, 2),
            "ultima_saida": ultima.isoformat() if ultima else None,
            "dias_sem_saida": (referencia - ultima).days if ultima else None
        })

    itens.sort(key=lambda i: -i["valor_brl"])
    total_estoque = sum(int(p["estoque_atual"]) * float(p["custo_unitario_brl"]) for p in produtos) or 1.0
    total_parado = sum(i["valor_brl"] for i in itens)

    return {
        "janela_dias": janela_dias,
        "itens": itens,
        "valor_parado_brl": round(total_parado, 2),
        "percentual_do_estoque": round(total_parado / total_estoque * 100, 1)
    }


def relatorio_completo(produtos, movimentacoes, hoje=None):
    return {
        "data_referencia": data_de_referencia(movimentacoes, hoje).isoformat(),
        "valor_estoque_brl": round(sum(int(p["estoque_atual"]) * float(p["custo_unitario_brl"]) for p in produtos), 2),
        "abc": curva_abc(produtos, movimentacoes),
        "giro": giro_por_categoria(produtos, movimentacoes, hoje),
        "parado": estoque_parado(produtos, movimentacoes, hoje)
    }
