# ==========================================
# SMART AI — ferramentas de consulta
# ==========================================
#
# Cada ferramenta consulta o banco e devolve dados prontos (dicionários).
# O modo local monta as respostas com elas; no modo OpenAI o modelo
# chama as mesmas ferramentas (function calling) e escreve a resposta.

from datetime import date, datetime, timedelta

from app.core import forecast, nlp, reports
from app.database import orders, stock_db


def _dia(valor):
    if isinstance(valor, date):
        return valor
    return datetime.strptime(str(valor)[:10], "%Y-%m-%d").date()


def _entrada(tipo):
    return tipo.startswith("Entrada") or tipo.startswith("Devolução")


def _saida(tipo):
    return tipo.startswith("Saída")


class Ferramentas:

    def __init__(self, conexao, hoje=None):
        self.conexao = conexao
        self._hoje = hoje
        self._cache = {}

    # ---------- Dados em cache (uma leitura por pergunta) ----------

    def _guardado(self, chave, funcao):
        if chave not in self._cache:
            self._cache[chave] = funcao()
        return self._cache[chave]

    @property
    def produtos(self):
        return self._guardado("produtos", lambda: stock_db.listar_produtos(self.conexao))

    @property
    def por_sku(self):
        return self._guardado("por_sku", lambda: {p["sku"]: p for p in self.produtos})

    @property
    def movimentacoes(self):
        return self._guardado("movs", lambda: stock_db.listar_movimentacoes(self.conexao))

    @property
    def fornecedores(self):
        return self._guardado("forn", lambda: stock_db.listar_fornecedores(self.conexao))

    @property
    def categorias(self):
        return sorted({p["categoria"] for p in self.produtos})

    @property
    def hoje(self):
        return self._guardado("hoje", lambda: forecast.data_de_referencia(self.movimentacoes, self._hoje))

    @property
    def previsao(self):
        return self._guardado("prev", lambda: forecast.prever(self.produtos, self.movimentacoes, hoje=self.hoje))

    @property
    def previsao_por_sku(self):
        return self._guardado("prev_sku", lambda: {i["sku"]: i for i in self.previsao["itens"]})

    @property
    def abc(self):
        return self._guardado("abc", lambda: reports.curva_abc(self.produtos, self.movimentacoes))

    @property
    def pedidos(self):
        return self._guardado("pedidos", lambda: orders.listar_pedidos(self.conexao))

    def _filtrar(self, itens, categoria=None, fornecedor=None, chave_forn="id_fornecedor"):
        if categoria:
            itens = [i for i in itens if i.get("categoria") == categoria]
        if fornecedor:
            itens = [i for i in itens if i.get(chave_forn) == fornecedor]
        return itens

    # ---------- Ferramentas ----------

    def resumo_geral(self):
        produtos = self.produtos
        resumo_prev = forecast.resumo(self.previsao)
        parado = reports.estoque_parado(self.produtos, self.movimentacoes, self.hoje)
        abertos = [p for p in self.pedidos if p["status"] in ("Aberto", "Enviado")]
        return {
            "data_referencia": self.hoje.isoformat(),
            "produtos": len(produtos),
            "unidades_em_estoque": sum(int(p["estoque_atual"]) for p in produtos),
            "valor_estoque_brl": round(sum(p["valor_estoque_brl"] for p in produtos), 2),
            "criticos": sum(1 for p in produtos if p["status"] == "low"),
            "estoque_baixo": sum(1 for p in produtos if p["status"] == "warning"),
            "sem_estoque": resumo_prev["por_situacao"].get("sem_estoque", 0),
            "comprar_agora": resumo_prev["por_situacao"].get("comprar_agora", 0),
            "itens_a_comprar": resumo_prev["itens_a_comprar"],
            "custo_compras_brl": resumo_prev["custo_total_brl"],
            "proxima_data_limite": resumo_prev["proxima_data_limite"],
            "valor_parado_brl": parado["valor_parado_brl"],
            "produtos_parados": len(parado["itens"]),
            "pedidos_em_andamento": len(abertos),
            "valor_pedidos_em_andamento_brl": round(sum(p["total_brl"] for p in abertos), 2),
        }

    def buscar_produtos(self, termo):
        skus, exato = nlp.encontrar_produtos(termo, self.produtos)
        return {"exato": exato, "produtos": [self._produto_curto(self.por_sku[s]) for s in skus]}

    def _produto_curto(self, p):
        item = self.previsao_por_sku.get(p["sku"], {})
        return {
            "sku": p["sku"], "produto": p["produto"], "categoria": p["categoria"],
            "estoque_atual": p["estoque_atual"], "unidade": p["unidade"],
            "estoque_minimo": p["estoque_minimo"], "estoque_maximo": p["estoque_maximo"],
            "status": {"low": "Crítico", "warning": "Estoque baixo"}.get(p["status"], "Normal"),
            "situacao_compra": item.get("situacao"),
            "cobertura_dias": item.get("cobertura_dias"),
        }

    def detalhes_produto(self, sku):
        p = self.por_sku.get(sku)
        if not p:
            return {"erro": f"Produto {sku} não encontrado."}
        item = self.previsao_por_sku.get(sku, {})
        classe = next((i["classe"] for i in self.abc["itens"] if i["sku"] == sku), None)
        historico = [m for m in self.movimentacoes if m["sku"] == sku][:5]
        em_pedido = next((
            {"id_pedido": ped["id_pedido"], "status": ped["status"], "quantidade": it["quantidade"]}
            for ped in self.pedidos if ped["status"] in ("Aberto", "Enviado")
            for it in ped["itens"] if it["sku"] == sku), None)
        ultima_saida = next((m["data_hora"][:10] for m in self.movimentacoes if m["sku"] == sku and _saida(m["tipo_movimentacao"])), None)
        return {
            **self._produto_curto(p),
            "localizacao": p.get("localizacao"),
            "custo_unitario_brl": p["custo_unitario_brl"],
            "preco_venda_brl": p.get("preco_venda_brl"),
            "valor_estoque_brl": p["valor_estoque_brl"],
            "fornecedor": p.get("fornecedor"),
            "id_fornecedor": p.get("id_fornecedor_padrao"),
            "prazo_entrega_dias": p.get("lead_time_dias"),
            "classe_abc": classe,
            "demanda_diaria": item.get("demanda_diaria"),
            "ponto_pedido": item.get("ponto_pedido"),
            "estoque_seguranca": item.get("estoque_seguranca"),
            "ruptura_prevista": item.get("ruptura_prevista"),
            "comprar_ate": item.get("comprar_ate"),
            "quantidade_sugerida": item.get("quantidade_sugerida"),
            "ultima_saida": ultima_saida,
            "em_pedido_aberto": em_pedido,
            "ultimas_movimentacoes": [
                {"data": m["data_hora"][:16], "tipo": m["tipo_movimentacao"], "quantidade": m["quantidade"],
                 "documento": m.get("documento_ref"), "responsavel": m.get("responsavel")}
                for m in historico
            ],
        }

    def produtos_para_repor(self, categoria=None, fornecedor=None):
        itens = [self._produto_curto(p) for p in self._filtrar(self.produtos, categoria, fornecedor, "id_fornecedor_padrao")
                 if p["status"] in ("low", "warning")]
        for i in itens:
            p = self.por_sku[i["sku"]]
            i["sugestao_compra"] = p["sugestao_compra"]
        itens.sort(key=lambda i: (i["status"] != "Crítico", i["estoque_atual"] / max(i["estoque_minimo"], 1)))
        return {"criticos": sum(1 for i in itens if i["status"] == "Crítico"),
                "estoque_baixo": sum(1 for i in itens if i["status"] == "Estoque baixo"),
                "itens": itens}

    def previsao_compra(self, sku=None, fornecedor=None, categoria=None):
        if sku:
            item = self.previsao_por_sku.get(sku)
            return {"itens": [item] if item else []}
        itens = self._filtrar(self.previsao["itens"], categoria, fornecedor)
        a_comprar = sorted((i for i in itens if i["quantidade_sugerida"]), key=lambda i: i["comprar_ate"] or "9999")
        return {
            "data_referencia": self.hoje.isoformat(),
            "itens_a_comprar": len(a_comprar),
            "custo_total_brl": round(sum(i["custo_sugerido_brl"] for i in a_comprar), 2),
            "atrasados": sum(1 for i in a_comprar if i["comprar_ate"] and i["comprar_ate"] < self.hoje.isoformat()),
            "itens": a_comprar,
        }

    def movimentacoes_periodo(self, inicio, fim, sku=None, categoria=None, fornecedor=None, comparar=True):
        inicio, fim = _dia(inicio), _dia(fim)

        def somar(de, ate):
            entradas = saidas = valor_saidas = valor_entradas = 0
            contagem = 0
            por_produto = {}
            for m in self.movimentacoes:
                dia = _dia(m["data_hora"])
                if not (de <= dia <= ate):
                    continue
                p = self.por_sku.get(m["sku"], {})
                if sku and m["sku"] != sku:
                    continue
                if categoria and p.get("categoria") != categoria:
                    continue
                if fornecedor and p.get("id_fornecedor_padrao") != fornecedor:
                    continue
                qtd = abs(int(m["quantidade"]))
                valor = abs(float(m.get("valor_total_brl") or 0))
                contagem += 1
                if _entrada(m["tipo_movimentacao"]):
                    entradas += qtd
                    valor_entradas += valor
                elif _saida(m["tipo_movimentacao"]):
                    saidas += qtd
                    valor_saidas += valor
                    atual = por_produto.setdefault(m["sku"], {"sku": m["sku"], "produto": m.get("produto"), "quantidade": 0, "valor_brl": 0})
                    atual["quantidade"] += qtd
                    atual["valor_brl"] += valor
            ranking = sorted(por_produto.values(), key=lambda r: -r["quantidade"])
            return {
                "movimentacoes": contagem, "entradas": entradas, "saidas": saidas,
                "valor_entradas_brl": round(valor_entradas, 2), "valor_saidas_brl": round(valor_saidas, 2),
                "mais_saidas": [{**r, "valor_brl": round(r["valor_brl"], 2)} for r in ranking[:10]],
            }

        resultado = {"inicio": inicio.isoformat(), "fim": fim.isoformat(), **somar(inicio, fim)}
        if comparar:
            ini_ant, fim_ant = nlp.periodo_anterior(inicio, fim)
            anterior = somar(ini_ant, fim_ant)
            resultado["periodo_anterior"] = {"inicio": ini_ant.isoformat(), "fim": fim_ant.isoformat(),
                                             "entradas": anterior["entradas"], "saidas": anterior["saidas"]}
        datas = [_dia(m["data_hora"]) for m in self.movimentacoes]
        resultado["historico_ate"] = max(datas).isoformat() if datas else None
        return resultado

    def curva_abc(self, classe=None):
        abc = self.abc
        itens = [i for i in abc["itens"] if not classe or i["classe"] == classe]
        return {"resumo": abc["resumo"], "valor_total_brl": abc["valor_total_brl"], "itens": itens}

    def estoque_parado(self, categoria=None):
        parado = reports.estoque_parado(self.produtos, self.movimentacoes, self.hoje)
        itens = self._filtrar(parado["itens"], categoria)
        return {**parado, "itens": itens, "valor_filtrado_brl": round(sum(i["valor_brl"] for i in itens), 2)}

    def giro_categorias(self):
        return reports.giro_por_categoria(self.produtos, self.movimentacoes, self.hoje)

    def valor_estoque(self, categoria=None):
        por_categoria = {}
        for p in self.produtos:
            por_categoria[p["categoria"]] = por_categoria.get(p["categoria"], 0) + p["valor_estoque_brl"]
        total = sum(por_categoria.values())
        lista = sorted(({"categoria": c, "valor_brl": round(v, 2), "percentual": round(100 * v / total, 1) if total else 0}
                        for c, v in por_categoria.items()), key=lambda x: -x["valor_brl"])
        if categoria:
            lista = [x for x in lista if x["categoria"] == categoria]
        mais_valiosos = sorted(self._filtrar(self.produtos, categoria), key=lambda p: -p["valor_estoque_brl"])[:5]
        return {"total_brl": round(total, 2), "categorias": lista,
                "mais_valiosos": [{"sku": p["sku"], "produto": p["produto"], "valor_brl": p["valor_estoque_brl"]} for p in mais_valiosos]}

    def pedidos_compra(self, status=None, id_pedido=None, fornecedor=None):
        if id_pedido:
            pedido = next((p for p in self.pedidos if p["id_pedido"] == id_pedido), None)
            return {"pedidos": [pedido] if pedido else []}
        pedidos = [p for p in self.pedidos
                   if (not status or p["status"] == status) and (not fornecedor or p["id_fornecedor"] == fornecedor)]
        return {"pedidos": pedidos, "sugestoes_pendentes": len(orders.sugestoes(self.conexao, hoje=self.hoje))}

    def fornecedor_info(self, id_fornecedor):
        f = next((x for x in self.fornecedores if x["id_fornecedor"] == id_fornecedor), None)
        if not f:
            return {"erro": "Fornecedor não encontrado."}
        produtos = [p for p in self.produtos if p.get("id_fornecedor_padrao") == id_fornecedor]
        compra = self.previsao_compra(fornecedor=id_fornecedor)
        abertos = [p for p in self.pedidos if p["id_fornecedor"] == id_fornecedor and p["status"] in ("Aberto", "Enviado")]
        return {**f, "produtos": len(produtos),
                "valor_estoque_brl": round(sum(p["valor_estoque_brl"] for p in produtos), 2),
                "itens_a_comprar": compra["itens_a_comprar"], "custo_compra_brl": compra["custo_total_brl"],
                "pedidos_em_andamento": [{"id_pedido": p["id_pedido"], "status": p["status"], "total_brl": p["total_brl"]} for p in abertos]}

    def anomalias(self):
        return {"itens": forecast.anomalias(self.movimentacoes, hoje=self.hoje)}


# ---------- Descrição das ferramentas para a OpenAI ----------

def _func(nome, descricao, propriedades=None, obrigatorios=None):
    return {
        "type": "function",
        "name": nome,
        "description": descricao,
        "parameters": {
            "type": "object",
            "properties": propriedades or {},
            "required": obrigatorios or [],
            "additionalProperties": False,
        },
    }


_CAT = {"type": "string", "description": "Nome exato da categoria (opcional)"}
_FORN = {"type": "string", "description": "Código do fornecedor, ex.: FOR-004 (opcional)"}
_SKU = {"type": "string", "description": "SKU do produto, ex.: SKU-1005"}

FERRAMENTAS_OPENAI = [
    _func("resumo_geral", "Visão geral: valor do estoque, críticos, itens a comprar, estoque parado, pedidos em andamento."),
    _func("buscar_produtos", "Encontra produtos pelo nome (aceita partes e erros) ou SKU. Use antes de detalhes_produto.",
          {"termo": {"type": "string"}}, ["termo"]),
    _func("detalhes_produto", "Tudo sobre um produto: estoque, status, custo, fornecedor, previsão, classe ABC, últimas movimentações.",
          {"sku": _SKU}, ["sku"]),
    _func("produtos_para_repor", "Produtos críticos e com estoque baixo (no mínimo ou abaixo).",
          {"categoria": _CAT, "fornecedor": _FORN}),
    _func("previsao_compra", "Ponto de pedido: o que comprar, quanto e até quando (demanda dos últimos 90 dias e prazo do fornecedor).",
          {"sku": _SKU, "fornecedor": _FORN, "categoria": _CAT}),
    _func("movimentacoes_periodo", "Entradas e saídas num período (datas AAAA-MM-DD), com ranking dos mais saídos e comparação com o período anterior.",
          {"inicio": {"type": "string"}, "fim": {"type": "string"}, "sku": _SKU, "categoria": _CAT, "fornecedor": _FORN},
          ["inicio", "fim"]),
    _func("curva_abc", "Curva ABC de consumo (A = 80% do valor consumido).", {"classe": {"type": "string", "enum": ["A", "B", "C"]}}),
    _func("estoque_parado", "Produtos com estoque e sem saída há 60 dias.", {"categoria": _CAT}),
    _func("giro_categorias", "Giro anual e cobertura em dias por categoria."),
    _func("valor_estoque", "Valor do estoque a custo, total e por categoria.", {"categoria": _CAT}),
    _func("pedidos_compra", "Pedidos de compra (status Aberto, Enviado, Recebido, Cancelado).",
          {"status": {"type": "string", "enum": ["Aberto", "Enviado", "Recebido", "Cancelado"]},
           "id_pedido": {"type": "string", "description": "Ex.: PC-0001"}, "fornecedor": _FORN}),
    _func("fornecedor_info", "Dados de um fornecedor, prazo de entrega, produtos e o que comprar dele.",
          {"id_fornecedor": {"type": "string"}}, ["id_fornecedor"]),
    _func("anomalias", "Saídas dos últimos 30 dias muito acima do normal do produto."),
]


def executar(ferramentas, nome, argumentos):
    funcao = getattr(ferramentas, nome, None)
    if not funcao or nome.startswith("_") or not callable(funcao):
        return {"erro": f"Ferramenta {nome} não existe."}
    try:
        argumentos = {k: v for k, v in (argumentos or {}).items() if v not in (None, "")}
        return funcao(**argumentos)
    except (TypeError, ValueError, KeyError) as erro:
        return {"erro": str(erro)}
