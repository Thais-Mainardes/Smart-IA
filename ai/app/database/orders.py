# ==========================================
# SMART STOCK MANAGER
# Pedidos de compra
# ==========================================
#
# Ciclo: Aberto → Enviado → Recebido (ou Cancelado).
# Ao receber, cada item vira uma "Entrada (Compra)" no estoque,
# com o número do pedido como documento.

from app.core import forecast
from app.database import auditoria, stock_db
from app.database.extras import agora
from app.database.stock_db import ErroDeNegocio, _registrar, _trava


TRANSICOES = {
    "enviar": ("Aberto", "Enviado"),
    "cancelar": (("Aberto", "Enviado"), "Cancelado"),
}


def _proximo_id(conexao):
    return stock_db._proximo_id(conexao, "pedidos_compra", "id_pedido", "PC-", 4)


def _itens(conexao, id_pedido):
    return [dict(linha) for linha in conexao.execute(
        """SELECT i.*, p.produto, p.unidade, p.estoque_atual, p.estoque_maximo,
                  ROUND(i.quantidade * i.custo_unitario_brl, 2) AS total_brl
           FROM itens_pedido i JOIN produtos p ON p.sku = i.sku
           WHERE i.id_pedido = ? ORDER BY p.produto""",
        (id_pedido,)
    )]


def _montar(conexao, linha):
    pedido = dict(linha)
    pedido["itens"] = _itens(conexao, pedido["id_pedido"])
    pedido["total_itens"] = len(pedido["itens"])
    pedido["total_brl"] = round(sum(i["total_brl"] for i in pedido["itens"]), 2)
    return pedido


SQL_PEDIDO = """
    SELECT pc.*, f.razao_social AS fornecedor, f.cnpj, f.email AS email_fornecedor,
           f.contato_principal, f.telefone, f.lead_time_dias
    FROM pedidos_compra pc JOIN fornecedores f ON f.id_fornecedor = pc.id_fornecedor
"""


def listar_pedidos(conexao):
    return [_montar(conexao, linha) for linha in conexao.execute(SQL_PEDIDO + " ORDER BY pc.criado_em DESC, pc.id_pedido DESC")]


def buscar_pedido(conexao, id_pedido):
    linha = conexao.execute(SQL_PEDIDO + " WHERE pc.id_pedido = ?", (id_pedido,)).fetchone()

    if linha is None:
        raise ErroDeNegocio("Pedido não encontrado.", 404)

    return _montar(conexao, linha)


def _em_pedidos_abertos(conexao):
    """SKUs que já estão num pedido aberto ou enviado (para não pedir de novo)."""
    return {linha[0] for linha in conexao.execute(
        """SELECT i.sku FROM itens_pedido i JOIN pedidos_compra pc ON pc.id_pedido = i.id_pedido
           WHERE pc.status IN ('Aberto', 'Enviado')"""
    )}


def sugestoes(conexao, hoje=None):
    """Itens da previsão que precisam de compra, agrupados por fornecedor."""
    previsao = forecast.prever(
        stock_db.listar_produtos(conexao),
        stock_db.listar_movimentacoes(conexao),
        hoje=hoje
    )
    ja_pedidos = _em_pedidos_abertos(conexao)
    grupos = {}

    for item in previsao["itens"]:
        if not item["quantidade_sugerida"] or item["sku"] in ja_pedidos:
            continue

        grupo = grupos.setdefault(item["id_fornecedor"], {
            "id_fornecedor": item["id_fornecedor"],
            "fornecedor": item["fornecedor"],
            "prazo_dias": item["prazo_dias"],
            "itens": [],
        })
        grupo["itens"].append(item)

    lista = list(grupos.values())
    for grupo in lista:
        grupo["total_brl"] = round(sum(i["custo_sugerido_brl"] for i in grupo["itens"]), 2)
        grupo["comprar_ate"] = min((i["comprar_ate"] for i in grupo["itens"] if i["comprar_ate"]), default=None)

    lista.sort(key=lambda g: g["comprar_ate"] or "9999")
    return lista


def criar_pedido(conexao, id_fornecedor, itens, usuario=None, observacao=""):
    with _trava, conexao:
        if not conexao.execute("SELECT 1 FROM fornecedores WHERE id_fornecedor = ?", (id_fornecedor,)).fetchone():
            raise ErroDeNegocio("Fornecedor não encontrado.")

        limpos = {}
        for item in itens or []:
            sku = str(item.get("sku", "")).strip()
            try:
                quantidade = int(item.get("quantidade"))
            except (TypeError, ValueError):
                raise ErroDeNegocio(f"Quantidade inválida para {sku}.")
            if quantidade <= 0:
                continue
            produto = stock_db.buscar_produto(conexao, sku)
            limpos[sku] = (quantidade, produto["custo_unitario_brl"])

        if not limpos:
            raise ErroDeNegocio("O pedido precisa ter pelo menos um item com quantidade.")

        id_pedido = _proximo_id(conexao)
        conexao.execute(
            """INSERT INTO pedidos_compra (id_pedido, id_fornecedor, status, criado_em, criado_por, observacao)
               VALUES (?, ?, 'Aberto', ?, ?, ?)""",
            (id_pedido, id_fornecedor, agora(), usuario, str(observacao or "")[:300] or None)
        )
        conexao.executemany(
            "INSERT INTO itens_pedido (id_pedido, sku, quantidade, custo_unitario_brl) VALUES (?, ?, ?, ?)",
            [(id_pedido, sku, q, c) for sku, (q, c) in limpos.items()]
        )
        auditoria.registrar(conexao, "criar", "pedido", id_pedido, depois={
            "id_fornecedor": id_fornecedor,
            "itens": {sku: q for sku, (q, _c) in limpos.items()},
            "total_brl": round(sum(q * c for q, c in limpos.values()), 2),
        })

    return buscar_pedido(conexao, id_pedido)


def gerar_pedidos_sugeridos(conexao, usuario=None, fornecedores=None, hoje=None):
    """Cria um pedido por fornecedor com as sugestões (ou só dos fornecedores informados)."""
    criados = []

    for grupo in sugestoes(conexao, hoje):
        if fornecedores and grupo["id_fornecedor"] not in fornecedores:
            continue

        criados.append(criar_pedido(
            conexao,
            grupo["id_fornecedor"],
            [{"sku": i["sku"], "quantidade": i["quantidade_sugerida"]} for i in grupo["itens"]],
            usuario,
            "Gerado pela previsão de demanda (até o estoque máximo)."
        ))

    return criados


def mudar_status(conexao, id_pedido, acao, usuario=None):
    with _trava, conexao:
        pedido = buscar_pedido(conexao, id_pedido)

        if acao == "enviar":
            if pedido["status"] != "Aberto":
                raise ErroDeNegocio(f"Só pedidos abertos podem ser enviados (este está {pedido['status'].lower()}).", 409)
            conexao.execute(
                "UPDATE pedidos_compra SET status = 'Enviado', enviado_em = ? WHERE id_pedido = ?",
                (agora(), id_pedido)
            )

        elif acao == "cancelar":
            if pedido["status"] not in ("Aberto", "Enviado"):
                raise ErroDeNegocio(f"Este pedido já está {pedido['status'].lower()}.", 409)
            conexao.execute("UPDATE pedidos_compra SET status = 'Cancelado' WHERE id_pedido = ?", (id_pedido,))

        elif acao == "receber":
            if pedido["status"] not in ("Aberto", "Enviado"):
                raise ErroDeNegocio(f"Este pedido já está {pedido['status'].lower()}.", 409)

            for item in pedido["itens"]:
                _registrar(conexao, {
                    "sku": item["sku"],
                    "tipo_movimentacao": "Entrada (Compra)",
                    "quantidade": item["quantidade"],
                    "documento_ref": id_pedido,
                    "parceiro_origem_destino": pedido["fornecedor"],
                    "responsavel": usuario
                }, permitir_acima_do_maximo=True)

            conexao.execute(
                "UPDATE pedidos_compra SET status = 'Recebido', recebido_em = ?, recebido_por = ? WHERE id_pedido = ?",
                (agora(), usuario, id_pedido)
            )

        else:
            raise ErroDeNegocio("Ação inválida. Use enviar, receber ou cancelar.")

        novo_status = {"enviar": "Enviado", "cancelar": "Cancelado", "receber": "Recebido"}[acao]
        auditoria.registrar(conexao, acao, "pedido", id_pedido, {"status": pedido["status"]}, {"status": novo_status})

    return buscar_pedido(conexao, id_pedido)
