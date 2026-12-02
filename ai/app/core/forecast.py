# ==========================================
# SMART STOCK MANAGER
# Previsão de demanda e ponto de pedido
# ==========================================
#
# Para cada produto:
#   demanda diária     = saídas nos últimos N dias ÷ N
#   estoque segurança  = z × desvio da demanda diária × √prazo do fornecedor
#   ponto de pedido    = demanda diária × prazo + estoque de segurança
#   cobertura          = estoque atual ÷ demanda diária (em dias)
#   ruptura prevista   = hoje + cobertura
#   comprar até        = ruptura prevista − prazo do fornecedor
#
# Anomalias: saídas cuja quantidade fica muito acima do padrão do produto
# (z-score robusto, pela mediana e pelo desvio absoluto mediano).

import math
from datetime import date, datetime, timedelta
from statistics import median


JANELA_DIAS = 90
NIVEL_SERVICO_Z = 1.65      # ~95% de chance de não faltar durante o prazo
LIMITE_ANOMALIA = 3.5       # z-score robusto
JANELA_ANOMALIA_DIAS = 30


def _data(valor):
    if isinstance(valor, date):
        return valor
    texto = str(valor or "").strip()
    for formato in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


def data_de_referencia(movimentacoes, hoje=None):
    """Hoje, ou o dia seguinte à última movimentação se o histórico estiver no futuro."""
    hoje = hoje or date.today()
    datas = [d for d in (_data(m.get("data_hora")) for m in movimentacoes) if d]
    return max([hoje, *datas]) if datas else hoje


def _saidas_por_dia(movimentacoes, sku, inicio, fim):
    dias = (fim - inicio).days
    serie = [0.0] * dias

    for movimento in movimentacoes:
        if movimento.get("sku") != sku or float(movimento.get("quantidade", 0)) >= 0:
            continue
        if not str(movimento.get("tipo_movimentacao", "")).startswith("Saída"):
            continue

        dia = _data(movimento.get("data_hora"))
        if dia and inicio <= dia < fim:
            serie[(dia - inicio).days] += abs(float(movimento["quantidade"]))

    return serie


def _desvio(valores):
    if len(valores) < 2:
        return 0.0
    media = sum(valores) / len(valores)
    return math.sqrt(sum((v - media) ** 2 for v in valores) / (len(valores) - 1))


def prever(produtos, movimentacoes, hoje=None, janela_dias=JANELA_DIAS):
    """Lista um item por produto, do mais urgente para o menos urgente."""
    referencia = data_de_referencia(movimentacoes, hoje)
    fim = referencia + timedelta(days=1)
    inicio = fim - timedelta(days=janela_dias)

    resultado = []

    for produto in produtos:
        serie = _saidas_por_dia(movimentacoes, produto["sku"], inicio, fim)
        demanda = sum(serie) / janela_dias
        desvio = _desvio(serie)
        prazo = int(produto.get("lead_time_dias") or 3)
        estoque = int(produto["estoque_atual"])
        maximo = int(produto["estoque_maximo"])

        seguranca = math.ceil(NIVEL_SERVICO_Z * desvio * math.sqrt(prazo))
        ponto_pedido = math.ceil(demanda * prazo) + seguranca

        if demanda > 0:
            cobertura = estoque / demanda
            ruptura = referencia + timedelta(days=int(cobertura))
            comprar_ate = ruptura - timedelta(days=prazo)
        else:
            cobertura = ruptura = comprar_ate = None

        if estoque <= 0 and demanda > 0:
            situacao = "sem_estoque"
        elif estoque <= ponto_pedido and demanda > 0:
            situacao = "comprar_agora"
        elif comprar_ate is not None and (comprar_ate - referencia).days <= 7:
            situacao = "comprar_em_breve"
        elif demanda == 0:
            situacao = "sem_giro"
        else:
            situacao = "ok"

        precisa = situacao in ("sem_estoque", "comprar_agora", "comprar_em_breve")
        sugerido = max(maximo - estoque, 0) if precisa else 0

        resultado.append({
            "sku": produto["sku"],
            "produto": produto["produto"],
            "categoria": produto["categoria"],
            "unidade": produto["unidade"],
            "id_fornecedor": produto["id_fornecedor_padrao"],
            "fornecedor": produto.get("fornecedor"),
            "prazo_dias": prazo,
            "estoque_atual": estoque,
            "estoque_minimo": int(produto["estoque_minimo"]),
            "estoque_maximo": maximo,
            "demanda_diaria": round(demanda, 2),
            "estoque_seguranca": seguranca,
            "ponto_pedido": ponto_pedido,
            "cobertura_dias": None if cobertura is None else round(cobertura, 1),
            "ruptura_prevista": ruptura.isoformat() if ruptura else None,
            "comprar_ate": comprar_ate.isoformat() if comprar_ate else None,
            "situacao": situacao,
            "quantidade_sugerida": sugerido,
            "custo_sugerido_brl": round(sugerido * float(produto["custo_unitario_brl"]), 2),
            "custo_unitario_brl": float(produto["custo_unitario_brl"])
        })

    ordem = {"sem_estoque": 0, "comprar_agora": 1, "comprar_em_breve": 2, "ok": 3, "sem_giro": 4}
    resultado.sort(key=lambda item: (
        ordem[item["situacao"]],
        item["comprar_ate"] or "9999-12-31",
        item["cobertura_dias"] if item["cobertura_dias"] is not None else 1e9
    ))

    return {"data_referencia": referencia.isoformat(), "janela_dias": janela_dias, "itens": resultado}


def anomalias(movimentacoes, hoje=None, janela_dias=JANELA_ANOMALIA_DIAS):
    """Saídas recentes muito acima do padrão do próprio produto."""
    referencia = data_de_referencia(movimentacoes, hoje)
    inicio = referencia - timedelta(days=janela_dias)

    por_produto = {}
    for movimento in movimentacoes:
        if str(movimento.get("tipo_movimentacao", "")).startswith("Saída"):
            por_produto.setdefault(movimento["sku"], []).append(movimento)

    encontradas = []

    for sku, saidas in por_produto.items():
        quantidades = [abs(float(m["quantidade"])) for m in saidas]
        if len(quantidades) < 5:
            continue

        mediana = median(quantidades)
        mad = median(abs(q - mediana) for q in quantidades) or 1.0

        for movimento in saidas:
            dia = _data(movimento.get("data_hora"))
            if not dia or dia < inicio:
                continue

            quantidade = abs(float(movimento["quantidade"]))
            z = 0.6745 * (quantidade - mediana) / mad

            if z >= LIMITE_ANOMALIA:
                encontradas.append({
                    "id_movimentacao": movimento["id_movimentacao"],
                    "data_hora": movimento["data_hora"],
                    "sku": sku,
                    "produto": movimento.get("produto"),
                    "tipo_movimentacao": movimento["tipo_movimentacao"],
                    "quantidade": int(quantidade),
                    "mediana_produto": mediana,
                    "vezes_acima": round(quantidade / mediana, 1) if mediana else None,
                    "score": round(z, 1)
                })

    encontradas.sort(key=lambda a: -a["score"])
    return encontradas


def resumo(previsao):
    itens = previsao["itens"]
    contagem = {}
    for item in itens:
        contagem[item["situacao"]] = contagem.get(item["situacao"], 0) + 1

    a_comprar = [i for i in itens if i["quantidade_sugerida"]]

    return {
        "por_situacao": contagem,
        "itens_a_comprar": len(a_comprar),
        "custo_total_brl": round(sum(i["custo_sugerido_brl"] for i in a_comprar), 2),
        "proxima_data_limite": min((i["comprar_ate"] for i in a_comprar if i["comprar_ate"]), default=None)
    }
