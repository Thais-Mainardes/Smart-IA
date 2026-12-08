# ==========================================
# SMART STOCK MANAGER — busca global, notificações e painel do fornecedor
# ==========================================

from datetime import datetime, timedelta

from app.core import ai_tools, nlp
from app.database import imagens

TELAS = [
    ("Dashboard", "index.html", "Indicadores, matriz de saídas e insights"),
    ("Produtos", "products.html", "Catálogo, níveis mínimo e máximo"),
    ("Movimentações", "movements.html", "Entradas, saídas e ajustes"),
    ("Compras", "compras.html", "Previsão, sugestões e pedidos de compra"),
    ("Fornecedores", "suppliers.html", "Parceiros, contatos e prazos"),
    ("Relatórios", "relatorios.html", "Curva ABC, giro, cobertura e estoque parado"),
    ("Auditoria", "auditoria.html", "Quem alterou o quê e quando"),
    ("Minha conta", "conta.html", "Senha, usuários e backups"),
    ("Privacidade e LGPD", "privacidade.html", "Como os dados pessoais são tratados"),
]

ACOES = [
    ("Nova movimentação", "movements.html?nova=1", "Registrar entrada, saída ou ajuste", None),
    ("Adicionar produto", "products.html?novo=1", "Cadastrar um produto", "admin"),
    ("Importar produtos de planilha", "products.html?importar=1", "Excel ou CSV", "admin"),
    ("Gerar pedidos sugeridos", "compras.html", "Comprar o que atingiu o ponto de pedido", "admin"),
    ("Exportar relatório em PDF", "relatorios.html", "Curva ABC, giro e estoque parado", None),
    ("Ver o tour do sistema", "index.html?tour=1", "Os 4 recursos principais em 30 segundos", None),
]


def _dia(texto):
    return datetime.strptime(str(texto)[:19], "%Y-%m-%d %H:%M:%S")


# ---------- Busca global ----------

def buscar(conexao, termo, usuario, limite=6):
    """Resultados agrupados para a busca do Ctrl+K."""
    termo = str(termo or "").strip()
    admin = (usuario or {}).get("perfil") == "admin"
    t = nlp.sem_acento(termo)

    def casa(*textos):
        return not t or all(p in nlp.sem_acento(" ".join(str(x or "") for x in textos)) for p in t.split())

    grupos = []

    telas = [{"titulo": n, "detalhe": d, "url": u} for n, u, d in TELAS
             if casa(n, d) and (admin or u != "auditoria.html")]
    acoes = [{"titulo": n, "detalhe": d, "url": u} for n, u, d, perfil in ACOES
             if casa(n, d) and (perfil is None or admin)]

    if t:
        f = ai_tools.Ferramentas(conexao)
        produtos = [p for p in f.produtos if casa(p["sku"], p["produto"], p["categoria"])]
        if not produtos:
            skus, _ = nlp.encontrar_produtos(termo, f.produtos)
            produtos = [f.por_sku[s] for s in skus]
        status = {"low": "Crítico", "warning": "Estoque baixo"}
        fotos = imagens.versoes(conexao)
        grupos.append(("Produtos", [{
            "titulo": p["produto"], "detalhe": f"{p['sku']} · {p['estoque_atual']} {p['unidade']} · {status.get(p['status'], 'Normal')}",
            "url": f"product.html?code={p['sku']}",
            "sku": p["sku"], "categoria": p["categoria"], "imagem": fotos.get(p["sku"], 0)} for p in produtos[:limite]]))

        fornecedores = [x for x in f.fornecedores if casa(x["id_fornecedor"], x["razao_social"], x["cidade_uf"], x["cnpj"])]
        grupos.append(("Fornecedores", [{
            "titulo": x["razao_social"], "detalhe": f"{x['id_fornecedor']} · {x['cidade_uf'] or ''}",
            "url": f"fornecedor.html?id={x['id_fornecedor']}"} for x in fornecedores[:limite]]))

        pedidos = [p for p in f.pedidos if casa(p["id_pedido"], p["fornecedor"], p["status"])]
        grupos.append(("Pedidos", [{
            "titulo": f"{p['id_pedido']} · {p['fornecedor']}", "detalhe": f"{p['status']} · R$ {p['total_brl']:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
            "url": f"compras.html?pedido={p['id_pedido']}"} for p in pedidos[:limite]]))

    grupos.append(("Ações", acoes[:limite]))
    grupos.append(("Telas", telas[:limite]))
    return [{"grupo": g, "itens": itens} for g, itens in grupos if itens]


# ---------- Notificações ----------

def notificacoes(conexao, usuario):
    """Avisos do momento. Cada um tem um id estável (a tela guarda quais já foram vistos)."""
    f = ai_tools.Ferramentas(conexao)
    hoje = f.hoje.isoformat()
    agora = datetime.now()
    avisos = []

    def aviso(id_, nivel, titulo, texto, url, quando=None):
        avisos.append({"id": id_, "nivel": nivel, "titulo": titulo, "texto": texto, "url": url,
                       "data": quando or agora.strftime("%Y-%m-%d %H:%M:%S")})

    itens = f.previsao["itens"]
    zerados = [i for i in itens if i["situacao"] == "sem_estoque"]
    if zerados:
        nomes = ", ".join(i["produto"] for i in zerados[:3]) + ("…" if len(zerados) > 3 else "")
        aviso(f"sem_estoque:{','.join(sorted(i['sku'] for i in zerados))}", "critico",
              f"{len(zerados)} produto(s) sem estoque", nomes, "compras.html")

    atrasados = [i for i in itens if i["quantidade_sugerida"] and i["comprar_ate"] and i["comprar_ate"] < hoje]
    if atrasados:
        aviso(f"compra_atrasada:{hoje}:{len(atrasados)}", "alerta",
              f"{len(atrasados)} compra(s) com prazo vencido",
              "Itens que já deveriam ter sido pedidos para não faltar.", "compras.html")

    for pedido in f.pedidos:
        if pedido["status"] == "Enviado" and pedido.get("enviado_em") and pedido.get("lead_time_dias"):
            previsto = _dia(pedido["enviado_em"]) + timedelta(days=int(pedido["lead_time_dias"]))
            if previsto < agora:
                aviso(f"pedido_atrasado:{pedido['id_pedido']}", "alerta", f"Pedido {pedido['id_pedido']} atrasado",
                      f"{pedido['fornecedor']} deveria ter entregue em {previsto:%d/%m}.", "compras.html")
        if pedido["status"] == "Recebido" and pedido.get("recebido_em") and _dia(pedido["recebido_em"]) > agora - timedelta(days=2):
            aviso(f"pedido_recebido:{pedido['id_pedido']}", "info", f"Pedido {pedido['id_pedido']} recebido",
                  f"{pedido['fornecedor']} · por {pedido.get('recebido_por') or '—'}", "compras.html", pedido["recebido_em"])

    for a in f.anomalias()["itens"][:3]:
        aviso(f"anomalia:{a['id_movimentacao']}", "alerta", "Saída fora do padrão",
              f"{a['produto']}: {a['quantidade']} ({a['vezes_acima']}× o normal)", "movements.html", a["data_hora"])

    if (usuario or {}).get("perfil") == "admin":
        ontem = (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        bloqueios = conexao.execute(
            "SELECT chave, data_hora FROM auditoria WHERE acao = 'bloqueio' AND data_hora >= ? ORDER BY data_hora DESC",
            (ontem,)
        ).fetchall()
        for b in bloqueios[:3]:
            aviso(f"bloqueio:{b['chave']}:{b['data_hora']}", "critico", "Usuário bloqueado",
                  f"{b['chave']} errou a senha várias vezes.", "auditoria.html?acao=bloqueio", b["data_hora"])

    ordem = {"critico": 0, "alerta": 1, "info": 2}
    avisos.sort(key=lambda a: (ordem[a["nivel"]], a["data"]), reverse=False)
    return avisos


# ---------- Para hoje (topo do dashboard) ----------

def hoje(conexao):
    """Os três números que pedem ação: o que comprar, o que está parado e o que está atrasado."""
    f = ai_tools.Ferramentas(conexao)
    data = f.hoje.isoformat()
    resumo = f.resumo_geral()
    agora = datetime.now()

    urgentes = [i for i in f.previsao["itens"]
                if i["quantidade_sugerida"] and i["comprar_ate"] and i["comprar_ate"] <= data]
    atrasados, andamento = [], []
    for p in f.pedidos:
        if p["status"] in ("Aberto", "Enviado"):
            andamento.append(p)
        if p["status"] == "Enviado" and p.get("enviado_em") and p.get("lead_time_dias"):
            if _dia(p["enviado_em"]) + timedelta(days=int(p["lead_time_dias"])) < agora:
                atrasados.append(p)

    valor_total = resumo["valor_estoque_brl"] or 1
    return {
        "data_referencia": data,
        "comprar": {
            "itens": len(urgentes),
            "custo_brl": round(sum(i["custo_sugerido_brl"] for i in urgentes), 2),
            "sem_estoque": resumo["sem_estoque"],
            "fornecedores": len({i["id_fornecedor"] for i in urgentes}),
            "itens_total": resumo["itens_a_comprar"],
            "custo_total_brl": resumo["custo_compras_brl"],
        },
        "parado": {
            "valor_brl": resumo["valor_parado_brl"],
            "percentual": round(100 * resumo["valor_parado_brl"] / valor_total, 1),
            "produtos": resumo["produtos_parados"],
        },
        "entregas": {
            "atrasadas": len(atrasados),
            "em_andamento": len(andamento),
            "valor_em_andamento_brl": round(sum(p["total_brl"] for p in andamento), 2),
        },
    }


# ---------- Painel do fornecedor ----------

def painel_fornecedor(conexao, id_fornecedor):
    f = ai_tools.Ferramentas(conexao)
    dados = f.fornecedor_info(id_fornecedor)
    if "erro" in dados:
        return None

    produtos = [{**f._produto_curto(p), "valor_estoque_brl": p["valor_estoque_brl"]}
                for p in f.produtos if p.get("id_fornecedor_padrao") == id_fornecedor]
    pedidos = [p for p in f.pedidos if p["id_fornecedor"] == id_fornecedor]

    # Prazo real: do envio (ou da criação) até o recebimento; no prazo = chegou dentro do prazo cadastrado
    entregues = []
    for p in pedidos:
        if p["status"] == "Recebido" and p.get("recebido_em"):
            inicio = _dia(p.get("enviado_em") or p["criado_em"])
            dias = max((_dia(p["recebido_em"]) - inicio).total_seconds() / 86400, 0)
            entregues.append(dias)
    prazo = dados["lead_time_dias"]

    entradas = [m for m in f.movimentacoes if m["tipo_movimentacao"] == "Entrada (Compra)"
                and f.por_sku.get(m["sku"], {}).get("id_fornecedor_padrao") == id_fornecedor]

    return {
        **dados,
        "lista_produtos": sorted(produtos, key=lambda p: ({"Crítico": 0, "Estoque baixo": 1}.get(p["status"], 2), p["produto"])),
        "pedidos": pedidos,
        "indicadores": {
            "pedidos_total": len(pedidos),
            "pedidos_valor_brl": round(sum(p["total_brl"] for p in pedidos if p["status"] != "Cancelado"), 2),
            "pedidos_recebidos": len(entregues),
            "prazo_cadastrado_dias": prazo,
            "prazo_real_medio_dias": round(sum(entregues) / len(entregues), 1) if entregues else None,
            "entregas_no_prazo_pct": round(100 * sum(1 for d in entregues if d <= prazo) / len(entregues), 1) if entregues else None,
            "compras_historico_brl": round(sum(abs(float(m.get("valor_total_brl") or 0)) for m in entradas), 2),
            "ultima_entrada": max((m["data_hora"] for m in entradas), default=None),
        },
    }
