# ==========================================
# SMART AI ASSISTANT
# Análise do estoque do Smart Stock Manager
# ==========================================
#
# Funções puras: recebem os produtos e as movimentações
# (os mesmos objetos que o front-end guarda no navegador)
# e devolvem números e textos prontos para o assistente.

from datetime import date, datetime


# ==========================================
# NORMALIZAÇÃO DOS DADOS
# ==========================================

def _numero(valor, padrao=0):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return padrao


def _inteiro(valor):
    numero = _numero(valor)
    return int(numero) if numero == int(numero) else numero


def _data(texto):
    """Aceita "dd/mm/aaaa" (front-end) e "aaaa-mm-dd hh:mm:ss" (banco)."""
    texto = str(texto or "").strip()

    for formato in ("%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue

    return None


def normalizar_produtos(produtos):
    """Aceita produtos no formato do banco (sku, produto…) ou do front-end (code, name…)."""
    lista = []

    for produto in produtos or []:
        if not isinstance(produto, dict):
            continue

        lista.append({
            "codigo": str(produto.get("sku") or produto.get("code") or "").strip(),
            "nome": str(produto.get("produto") or produto.get("name") or "").strip() or "Sem nome",
            "categoria": str(produto.get("categoria") or produto.get("category") or "").strip() or "Sem categoria",
            "estoque": _numero(produto.get("estoque_atual", produto.get("stock"))),
            "minimo": _numero(produto.get("estoque_minimo", produto.get("minimumStock"))),
            "maximo": _numero(produto.get("estoque_maximo", produto.get("maximumStock")), None),
            "unidade": str(produto.get("unidade") or produto.get("unit") or "un").strip()
        })

    return lista


def normalizar_movimentacoes(movimentacoes):
    """Quantidade sempre positiva; tipo resumido em "Entrada" ou "Saída"."""
    lista = []

    for movimento in movimentacoes or []:
        if not isinstance(movimento, dict):
            continue

        data_movimento = _data(movimento.get("data_hora") or movimento.get("date"))

        if data_movimento is None:
            continue

        if "tipo_movimentacao" in movimento:
            quantidade = _numero(movimento.get("quantidade"))
            tipo = "Entrada" if quantidade > 0 else "Saída"
            quantidade = abs(quantidade)
        else:
            tipo = str(movimento.get("type", "")).strip()
            quantidade = abs(_numero(movimento.get("quantity")))

        lista.append({
            "data": data_movimento,
            "codigo": str(movimento.get("sku") or movimento.get("productCode") or "").strip(),
            "produto": str(movimento.get("produto") or movimento.get("product") or "").strip(),
            "tipo": tipo,
            "quantidade": quantidade
        })

    return lista


# ==========================================
# STATUS E INDICADORES
# ==========================================

LIMITE_CRITICO = 0.35  # mesma regra das views do banco


def status_produto(produto):
    """Normal acima do mínimo; Estoque baixo até o mínimo; Crítico até 35% do mínimo."""
    if produto["estoque"] <= produto["minimo"] * LIMITE_CRITICO:
        return "Crítico"

    if produto["estoque"] <= produto["minimo"]:
        return "Estoque baixo"

    return "Normal"


def sugestao_reposicao(produto):
    """Quantidade para chegar ao estoque máximo (ou 2× o mínimo, se não houver máximo)."""
    meta = produto["maximo"] if produto.get("maximo") else produto["minimo"] * 2
    return max(int(round(meta - produto["estoque"])), 0)


def consumo_diario(movimentacoes, produto, hoje=None, janela_dias=90):
    """Média de saídas por dia do produto na janela informada."""
    hoje = hoje or date.today()

    saidas = sum(
        movimento["quantidade"]
        for movimento in movimentacoes
        if movimento["tipo"] == "Saída"
        and _mesmo_produto(movimento, produto)
        and 0 <= (hoje - movimento["data"]).days <= janela_dias
    )

    return saidas / janela_dias


def dias_ate_acabar(movimentacoes, produto, hoje=None):
    consumo = consumo_diario(movimentacoes, produto, hoje)

    if consumo <= 0:
        return None

    return int(produto["estoque"] / consumo)


def _mesmo_produto(movimento, produto):
    if movimento["codigo"] and movimento["codigo"] == produto["codigo"]:
        return True

    return movimento["produto"].lower() == produto["nome"].lower()


def resumo_estoque(produtos, movimentacoes, hoje=None):
    """Resumo usado pelo assistente local, pelos insights e pelo modelo."""
    hoje = hoje or date.today()

    total_itens = sum(produto["estoque"] for produto in produtos)

    categorias = {}
    for produto in produtos:
        categorias[produto["categoria"]] = categorias.get(produto["categoria"], 0) + produto["estoque"]

    do_ano = [m for m in movimentacoes if m["data"].year == hoje.year]
    entradas_ano = sum(m["quantidade"] for m in do_ano if m["tipo"] == "Entrada")
    saidas_ano = sum(m["quantidade"] for m in do_ano if m["tipo"] == "Saída")

    detalhes = []
    for produto in produtos:
        detalhes.append({
            **produto,
            "status": status_produto(produto),
            "reposicao": sugestao_reposicao(produto),
            "dias_ate_acabar": dias_ate_acabar(movimentacoes, produto, hoje)
        })

    return {
        "data": hoje.strftime("%d/%m/%Y"),
        "total_produtos": len(produtos),
        "total_itens": total_itens,
        "categorias": dict(sorted(categorias.items(), key=lambda item: -item[1])),
        "entradas_ano": entradas_ano,
        "saidas_ano": saidas_ano,
        "produtos": detalhes
    }


# ==========================================
# INSIGHTS PARA O DASHBOARD
# ==========================================

def gerar_insights(produtos, movimentacoes, hoje=None, previsao=None):
    """Até três frases curtas com o que mais importa agora.

    Com a previsão de demanda (app/core/forecast.py), o segundo insight
    passa a ser a data limite de compra considerando o prazo do fornecedor.
    """
    resumo = resumo_estoque(produtos, movimentacoes, hoje)
    insights = []

    criticos = sorted(
        (p for p in resumo["produtos"] if p["status"] == "Crítico"),
        key=lambda p: p["estoque"] / max(p["minimo"], 1)
    )
    baixos = [p for p in resumo["produtos"] if p["status"] == "Estoque baixo"]

    if criticos or baixos:
        nomes = ", ".join(f"{p['nome']} (+{p['reposicao']})" for p in (criticos or baixos)[:3])
        insights.append({
            "icone": "!",
            "titulo": "Reposição urgente",
            "texto": (
                f"{len(criticos)} crítico(s) e {len(baixos)} com estoque baixo. "
                f"Comece por: {nomes}."
            )
        })
    else:
        insights.append({
            "icone": "✓",
            "titulo": "Estoque saudável",
            "texto": "Nenhum produto está no mínimo ou abaixo."
        })

    if previsao:
        a_comprar = [i for i in previsao["itens"] if i["quantidade_sugerida"]]
        if a_comprar:
            primeiro = min(a_comprar, key=lambda i: i["comprar_ate"] or "9999")
            custo = sum(i["custo_sugerido_brl"] for i in a_comprar)
            data_limite = (
                datetime.strptime(primeiro["comprar_ate"], "%Y-%m-%d").strftime("%d/%m")
                if primeiro["comprar_ate"] else "hoje"
            )
            insights.append({
                "icone": "◷",
                "titulo": "Ponto de pedido",
                "texto": (
                    f"{len(a_comprar)} itens atingiram o ponto de pedido (R$ {formatar_numero(round(custo))}). "
                    f"O prazo mais curto é {primeiro['produto']}: comprar até {data_limite} "
                    f"({primeiro['prazo_dias']} dias de entrega da {primeiro['fornecedor']})."
                )
            })
        previsao_usada = True
    else:
        previsao_usada = False

    com_previsao = [] if previsao_usada else [
        p for p in resumo["produtos"]
        if p["dias_ate_acabar"] is not None and p["estoque"] > 0 and p["status"] == "Normal"
    ]

    if com_previsao:
        proximo = min(com_previsao, key=lambda p: p["dias_ate_acabar"])
        insights.append({
            "icone": "◷",
            "titulo": "Próxima ruptura",
            "texto": (
                f"Entre os produtos ainda normais, {proximo['nome']} acaba em cerca de "
                f"{proximo['dias_ate_acabar']} dia(s) no ritmo dos últimos 90 dias."
            )
        })

    if resumo["categorias"] and resumo["total_itens"]:
        categoria, itens = next(iter(resumo["categorias"].items()))
        participacao = round(itens / resumo["total_itens"] * 100)
        insights.append({
            "icone": "▣",
            "titulo": "Concentração",
            "texto": f"{categoria} concentra {participacao}% dos itens em estoque."
        })

    return insights[:3]


def formatar_numero(valor):
    return f"{_inteiro(valor):,}".replace(",", ".")
