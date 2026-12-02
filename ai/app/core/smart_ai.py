# ==========================================
# SMART AI — motor local
# ==========================================
#
# Entende a pergunta (intenção + produto/fornecedor/categoria/período),
# lembra do assunto da conversa e responde com os dados do banco.
#
# A resposta é um dicionário:
#   texto      markdown simples (**negrito**, listas "- ", tabelas "| a | b |")
#   sugestoes  próximas perguntas (viram botões no chat)
#   acoes      links e ações (abrir tela, gerar pedido, baixar arquivo)
#   contexto   o que lembrar para a próxima pergunta
#   intencao   o que foi entendido

import re
from datetime import date, datetime, timedelta

from app.core import nlp
from app.core.ai_tools import Ferramentas
from app.database import orders


# ---------- Formatação ----------

def dinheiro(valor):
    texto = f"{float(valor or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def dinheiro_curto(valor):
    valor = float(valor or 0)
    if valor >= 1e6:
        return f"R$ {valor / 1e6:.2f} mi".replace(".", ",")
    if valor >= 1e4:
        return f"R$ {valor / 1e3:.0f} mil"
    return dinheiro(valor)


def num(valor, casas=0):
    texto = f"{float(valor or 0):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return texto


def dia(iso, ano=False):
    if not iso:
        return "—"
    a, m, d = str(iso)[:10].split("-")
    return f"{d}/{m}/{a}" if ano else f"{d}/{m}"


def tabela(cabecalho, linhas):
    partes = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    partes += ["| " + " | ".join(str(c) for c in linha) + " |" for linha in linhas]
    return "\n".join(partes)


def variacao(atual, anterior):
    if not anterior:
        return ""
    pct = 100 * (atual - anterior) / anterior
    seta = "▲" if pct > 0 else "▼" if pct < 0 else "="
    return f" ({seta} {abs(pct):.0f}% vs. período anterior)"


def curto(nome, limite=40):
    """Nome para tabelas: variações abreviadas ("(Pro / Reforçado)" → "(Pro)") e corte com reticências."""
    nome = re.sub(r"\(Pro / Reforçado\)$", "(Pro)", str(nome)).replace("(Compacto / Econômico)", "(Compacto)")
    return nome if len(nome) <= limite else nome[:limite - 1].rstrip() + "…"


def link_produto(sku, rotulo="Abrir produto"):
    return {"tipo": "link", "rotulo": rotulo, "url": f"product.html?code={sku}"}


LINK_COMPRAS = {"tipo": "link", "rotulo": "Abrir Compras", "url": "compras.html"}
LINK_RELATORIOS = {"tipo": "link", "rotulo": "Abrir Relatórios", "url": "relatorios.html"}


# ---------- Intenções ----------
# termo → peso. Termos com espaço são procurados como frase.

INTENCOES = {
    "saudacao": {"oi": 2, "ola": 2, "bom dia": 2, "boa tarde": 2, "boa noite": 2, "e ai": 2, "hello": 2},
    "agradecimento": {"obrigado": 3, "obrigada": 3, "valeu": 3, "brigado": 3, "agradeco": 3},
    "ajuda": {"ajuda": 3, "o que voce faz": 4, "o que voce sabe": 4, "o que posso perguntar": 4, "como usar": 3,
              "comandos": 3, "funcionalidades": 2},
    "conceito": {"o que e": 2, "o que significa": 3, "explica": 3, "explique": 3, "como funciona": 3,
                 "como e calculad": 3, "como calcula": 3, "definicao": 3, "significado": 3},
    "resumo": {"resumo": 3, "visao geral": 3, "como esta o estoque": 4, "situacao geral": 3, "panorama": 3,
               "como estamos": 3, "status geral": 3, "relatorio geral": 2},
    "repor": {"repor": 3, "reposicao": 3, "estoque baixo": 3, "acabando": 2, "faltando": 2, "falta": 1,
              "abaixo do minimo": 3, "minimo": 1, "critico": 2, "criticos": 2, "alerta": 2, "alertas": 2},
    "quando_comprar": {"quando comprar": 4, "quando devo comprar": 4, "quando pedir": 4, "ponto de pedido": 4,
                       "data limite": 3, "comprar ate": 3, "o que comprar": 3, "preciso comprar": 3,
                       "previsao de compra": 4, "quanto comprar": 3, "sugestao de compra": 3, "comprar agora": 3,
                       "lista de compra": 3, "comprar": 1},
    "ruptura": {"vai acabar": 4, "acaba quando": 4, "quando acaba": 4, "quando vai acabar": 4, "ruptura": 4,
                "dura quanto": 3, "quantos dias": 2, "cobertura": 2, "sem estoque": 2, "zerar": 2, "zerado": 2},
    "produto": {"quanto tenho": 3, "quantos tenho": 3, "quanto tem": 3, "quantos tem": 3, "tem quanto": 3,
                "detalhes": 2, "informacoes": 2, "info": 1, "localizacao": 2, "onde fica": 3, "preco": 2,
                "custa": 2, "status": 1},
    "historico": {"historico": 3, "ultimas movimentacoes": 4, "ultimos movimentos": 4, "extrato": 3,
                  "ultima entrada": 3, "ultima saida": 3},
    "movimentacoes": {"movimentacoes": 2, "movimentacao": 2, "entradas": 2, "saidas": 2, "entrou": 2, "saiu": 2,
                      "consumo": 2, "saldo": 1, "comparar": 2, "comparacao": 2},
    "ranking": {"mais saiu": 4, "mais saidas": 4, "mais vendido": 4, "mais vendidos": 4, "top": 2, "ranking": 3,
                "maior saida": 3, "maiores saidas": 3, "mais consumido": 4, "mais movimentado": 3, "campeao": 2},
    "abc": {"curva abc": 5, "abc": 4, "classe a": 4, "mais importantes": 3, "pareto": 4, "classificacao": 2},
    "parado": {"parado": 4, "parados": 4, "sem saida": 4, "sem giro": 3, "encalhado": 4, "encalhados": 4,
               "obsoleto": 3, "sem movimento": 4, "nao sai": 3, "capital parado": 4},
    "giro": {"giro": 4, "rotatividade": 4, "cobertura por categoria": 4, "turnover": 4},
    "valor": {"valor do estoque": 5, "valor em estoque": 5, "quanto vale": 4, "valor total": 3, "patrimonio": 3,
              "capital": 2, "dinheiro": 2, "mais caro": 3, "mais valiosos": 3, "investido": 3},
    "pedidos": {"pedidos": 3, "pedido": 2, "pedidos de compra": 4, "ordens de compra": 4, "em andamento": 2,
                "aberto": 1, "abertos": 2, "enviado": 2, "enviados": 2, "recebido": 1, "cancelado": 1, "chegar": 2},
    "fornecedor": {"fornecedor": 3, "fornecedores": 3, "contato": 2, "telefone": 3, "email": 2, "e-mail": 2,
                   "prazo de entrega": 3, "lead time": 3, "quem fornece": 4, "cnpj": 3},
    "anomalias": {"anomalia": 5, "anomalias": 5, "fora do padrao": 5, "estranho": 3, "suspeito": 3,
                  "incomum": 3, "atipic": 3, "anormal": 4},
    "gerar_pedido": {"gerar pedido": 5, "gere o pedido": 5, "gere pedido": 5, "criar pedido": 5, "crie o pedido": 5,
                     "faca o pedido": 5, "faz o pedido": 5, "gerar os pedidos": 5, "gerar todos": 4,
                     "monte o pedido": 5, "abrir pedido": 4},
    "categoria": {"por categoria": 3, "categorias": 2, "categoria": 1},
}

CONCEITOS = {
    "ponto de pedido": "**Ponto de pedido** é o nível de estoque em que você precisa comprar para não faltar enquanto o fornecedor entrega.\n\nAqui: demanda diária (média das saídas dos últimos 90 dias) × prazo do fornecedor + estoque de segurança.",
    "estoque de seguranca": "**Estoque de segurança** é a folga para picos de saída e atrasos.\n\nAqui: 1,65 × desvio-padrão das saídas diárias × √prazo do fornecedor — cobre 95% das variações.",
    "curva abc": "**Curva ABC** separa os produtos pelo valor consumido (saídas × custo):\n- **A**: os poucos que somam 80% do valor — controle rigoroso\n- **B**: os próximos 15%\n- **C**: os 5% restantes, normalmente muitos itens baratos",
    "giro": "**Giro** é quantas vezes o estoque \"se renova\" no ano: custo das saídas ÷ valor em estoque, anualizado. Giro alto = estoque enxuto; baixo = dinheiro parado.",
    "cobertura": "**Cobertura** é por quantos dias o estoque atual dura no ritmo de saída atual: estoque ÷ demanda diária.",
    "ruptura": "**Ruptura** é ficar sem estoque de um produto que tem demanda. A data prevista é hoje + cobertura.",
    "estoque parado": "**Estoque parado** são produtos com saldo e nenhuma saída nos últimos 60 dias — candidatos a promoção, devolução ou revisão do estoque mínimo.",
    "lead time": "**Lead time** (prazo de entrega) é quantos dias o fornecedor leva entre o pedido e a chegada. Ele entra no cálculo do ponto de pedido.",
    "estoque minimo": "**Estoque mínimo** é o limite de alerta cadastrado no produto. No mínimo ou abaixo, o status vira **Estoque baixo**; até 35% do mínimo, **Crítico**.",
}

PRONOMES = {"ele", "ela", "dele", "dela", "deles", "delas", "esse", "essa", "desse", "dessa", "nele", "nela",
            "mesmo", "isso", "este", "esta", "deste", "desta"}


def _pontuar(texto):
    """Soma os pesos dos termos de cada intenção; cada palavra da mensagem conta uma vez por intenção."""
    palavras = texto.split()
    notas = {}
    for intencao, termos in INTENCOES.items():
        nota, usadas = 0, set()
        for termo, peso in sorted(termos.items(), key=lambda t: -t[1]):
            if " " in termo:
                if nlp.tem_alguma(texto, [termo]):
                    nota += peso
                    usadas.update(termo.split())
                continue
            achada = next((p for p in palavras if p not in usadas and (
                nlp.parecida(p, termo) if len(termo) >= 5 else p == termo)), None)
            if achada:
                nota += peso
                usadas.add(achada)
        if nota:
            notas[intencao] = nota
    return notas


def _melhor(notas, *preferencia):
    if not notas:
        return None
    maior = max(notas.values())
    empatadas = [i for i, n in notas.items() if n == maior]
    for i in preferencia:
        if i in empatadas:
            return i
    return empatadas[0]


# ---------- Motor ----------

class SmartAI:

    def __init__(self, conexao, usuario=None, hoje=None):
        self.f = Ferramentas(conexao, hoje)
        self.conexao = conexao
        self.usuario = usuario or {}

    @property
    def admin(self):
        return self.usuario.get("perfil") == "admin"

    # Entender a pergunta -------------------------------------------------

    def entender(self, mensagem, contexto=None):
        contexto = dict(contexto or {})
        texto = nlp.normalizar(mensagem)
        palavras = set(texto.split())
        notas = _pontuar(texto)

        skus, exato = nlp.encontrar_produtos(mensagem, self.f.produtos)
        fornecedor = nlp.encontrar_fornecedor(mensagem, self.f.fornecedores)
        categoria = nlp.encontrar_categoria(mensagem, self.f.categorias)
        if fornecedor and categoria:
            nome_forn = set(nlp.palavras_chave(fornecedor["razao_social"]))
            if set(nlp.palavras_chave(categoria)) & nome_forn and not set(nlp.palavras_chave(categoria)) - nome_forn - {"e"}:
                categoria = None
            elif any(nlp.contem_parecida(list(nome_forn), w) for w in nlp.palavras_chave(categoria)):
                categoria = None
        periodo = nlp.periodo(mensagem, self.f.hoje)
        pedido = nlp.encontrar_pedido(mensagem)

        # Pergunta de continuação: "e dele?", "quando comprar ele?", "e o mouse?"
        continuacao = bool(palavras & PRONOMES) or texto.startswith(("e ", "e o ", "e a "))

        # "e o pro?" / "e o compacto?" → variação do produto da conversa
        quer_pro = bool(re.search(r"\bpro\b|reforcad", texto))
        quer_compacto = bool(re.search(r"compact|economic", texto))
        if contexto.get("skus") and (quer_pro or quer_compacto) and (not skus or set(skus) - set(contexto["skus"])):
            bases = {nlp._nome_base(self.f.por_sku[s]["produto"]) for s in contexto["skus"] if s in self.f.por_sku}
            familia = [p["sku"] for p in self.f.produtos if nlp._nome_base(p["produto"]) in bases]
            filtrados = [s for s in familia if (quer_pro and "Reforçado" in self.f.por_sku[s]["produto"])
                         or (quer_compacto and "Compacto" in self.f.por_sku[s]["produto"])]
            if filtrados:
                skus, exato, continuacao = filtrados, len(filtrados) == 1, True

        if not skus and not fornecedor and not categoria and continuacao:
            if contexto.get("skus"):
                skus, exato = contexto["skus"], contexto.get("exato", len(contexto["skus"]) == 1)
            elif contexto.get("fornecedor"):
                fornecedor = next((f for f in self.f.fornecedores if f["id_fornecedor"] == contexto["fornecedor"]), None)
            elif contexto.get("categoria"):
                categoria = contexto["categoria"]

        if not periodo and contexto.get("periodo") and continuacao:
            ini, fim, desc = contexto["periodo"]
            periodo = (date.fromisoformat(ini), date.fromisoformat(fim), desc)

        # "fornecedor dele" → fornecedor do produto em contexto
        if not fornecedor and "fornecedor" in notas and skus and (exato or len(skus) == 1):
            p = self.f.por_sku[skus[0]]
            fornecedor = next((f for f in self.f.fornecedores if f["id_fornecedor"] == p.get("id_fornecedor_padrao")), None)

        intencao = _melhor(notas, "gerar_pedido", "conceito", "abc", "parado", "giro", "valor", "anomalias",
                           "ranking", "historico", "ruptura", "quando_comprar", "repor", "pedidos",
                           "fornecedor", "movimentacoes", "resumo", "produto", "categoria")

        if "conceito" in notas and self._conceito(texto) and nlp.tem_alguma(texto, ["o que e", "o que significa", "explica", "explique", "como funciona", "como e calculad", "como calcula", "significado", "definicao"]):
            intencao = "conceito"

        # Continuação com assunto novo e intenção fraca ("e em outubro na categoria X?") → mesma intenção
        fortes = {k: v for k, v in notas.items() if k != "categoria"}
        if continuacao and contexto.get("intencao") and (not fortes or max(fortes.values()) <= 1) \
                and contexto["intencao"] not in ("saudacao", "agradecimento", "ajuda", "conceito"):
            intencao = contexto["intencao"]

        # Sem intenção clara: repete a da conversa se mudou só o assunto ("e o teclado?")
        if not intencao or (intencao == "saudacao" and (skus or fornecedor)):
            if (skus or fornecedor or categoria or periodo) and contexto.get("intencao") and continuacao:
                intencao = contexto["intencao"]
            elif skus:
                intencao = "produto"
            elif fornecedor:
                intencao = "fornecedor"
            elif categoria:
                intencao = "categoria"
            elif pedido:
                intencao = "pedidos"

        if pedido and intencao in (None, "produto", "movimentacoes", "fornecedor"):
            intencao = "pedidos"
        if intencao == "conceito" and not self._conceito(texto):
            del notas["conceito"]
            intencao = _melhor(notas, "quando_comprar", "abc", "giro", "parado", "ruptura") if notas else None
        if intencao == "movimentacoes" and nlp.tem_alguma(texto, ["mais saiu", "mais saidas", "top", "mais vendid"]):
            intencao = "ranking"
        if intencao == "categoria" and fornecedor and not categoria:
            intencao = "fornecedor"

        return {
            "texto": texto, "intencao": intencao, "skus": skus, "exato": exato,
            "fornecedor": fornecedor, "categoria": categoria, "periodo": periodo, "pedido": pedido,
            "notas": notas,
        }

    def _conceito(self, texto):
        for chave in CONCEITOS:
            if all(nlp.contem_parecida(texto.split(), w) or w in texto for w in chave.split()):
                return chave
        if "abc" in texto:
            return "curva abc"
        return None

    # Responder ----------------------------------------------------------

    def responder(self, mensagem, contexto=None):
        e = self.entender(mensagem, contexto)
        manipulador = getattr(self, f"_r_{e['intencao']}", None) if e["intencao"] else None
        resposta = manipulador(e) if manipulador else self._r_nao_entendi(e)

        resposta.setdefault("sugestoes", [])
        resposta.setdefault("acoes", [])
        resposta["intencao"] = e["intencao"]
        resposta["contexto"] = {
            "intencao": e["intencao"] if e["intencao"] not in ("saudacao", "agradecimento", "ajuda", "conceito") else (contexto or {}).get("intencao"),
            "skus": e["skus"][:12],
            "exato": e["exato"],
            "fornecedor": e["fornecedor"]["id_fornecedor"] if e["fornecedor"] else None,
            "categoria": e["categoria"],
            "periodo": [e["periodo"][0].isoformat(), e["periodo"][1].isoformat(), e["periodo"][2]] if e["periodo"] else None,
            **resposta.pop("contexto_extra", {}),
        }
        return resposta

    # ----- conversa -----

    def _r_saudacao(self, e):
        r = self.f.resumo_geral()
        hora = datetime.now().hour
        cumprimento = "Bom dia" if hora < 12 else "Boa tarde" if hora < 18 else "Boa noite"
        nome = self.usuario.get("nome", "").split(" ")[0]
        alerta = (f"Hoje há **{r['sem_estoque']} sem estoque** e **{r['comprar_agora']} para comprar agora**."
                  if r["sem_estoque"] or r["comprar_agora"] else "O estoque está em dia: nada no ponto de pedido.")
        return {"texto": f"{cumprimento}{', ' + nome if nome else ''}! {alerta} Em que posso ajudar?",
                "sugestoes": ["Quando devo comprar?", "Resumo do estoque", "O que mais saiu este mês?"]}

    def _r_agradecimento(self, e):
        return {"texto": "Por nada! Se precisar, é só perguntar.", "sugestoes": ["Resumo do estoque"]}

    def _r_ajuda(self, e):
        return {"texto": (
            "Pode perguntar do seu jeito — entendo erros de digitação e continuo o assunto (\"e dele?\", \"e o mouse?\"). Alguns exemplos:\n"
            "- **Estoque:** \"quanto tenho de notebook?\", \"onde fica o SKU-1010?\", \"resumo do estoque\"\n"
            "- **Compras:** \"quando devo comprar?\", \"o que comprar da Nexus?\", \"gere o pedido da Alpha\"\n"
            "- **Previsão:** \"quando o mouse vai acabar?\", \"saídas fora do padrão\"\n"
            "- **Movimentações:** \"o que mais saiu no mês passado?\", \"entradas dos últimos 15 dias\"\n"
            "- **Gestão:** \"curva ABC\", \"estoque parado\", \"giro por categoria\", \"valor do estoque\"\n"
            "- **Pedidos e fornecedores:** \"pedidos em andamento\", \"telefone da MegaPack\"\n"
            "- **Conceitos:** \"o que é ponto de pedido?\""),
            "sugestoes": ["Quando devo comprar?", "Curva ABC", "O que mais saiu no mês passado?"]}

    def _r_conceito(self, e):
        chave = self._conceito(e["texto"])
        seguintes = {"ponto de pedido": "Quando devo comprar?", "curva abc": "Mostre a curva ABC",
                     "giro": "Giro por categoria", "estoque parado": "Estoque parado",
                     "ruptura": "O que vai acabar primeiro?", "cobertura": "Giro por categoria"}
        return {"texto": CONCEITOS[chave], "sugestoes": [seguintes.get(chave, "Resumo do estoque")]}

    def _r_nao_entendi(self, e):
        return {"texto": "Não entendi bem. Tente citar um produto, fornecedor ou categoria, ou pergunte sobre compras, movimentações ou relatórios. Digite **ajuda** para ver exemplos.",
                "sugestoes": ["Ajuda", "Resumo do estoque", "Quando devo comprar?"]}

    # ----- visão geral -----

    def _r_resumo(self, e):
        if e["categoria"]:
            return self._r_categoria(e)
        r = self.f.resumo_geral()
        atrasado = r["proxima_data_limite"] and r["proxima_data_limite"] < r["data_referencia"]
        linhas = [
            f"**Visão geral em {dia(r['data_referencia'], True)}**",
            f"- {r['produtos']} produtos, {num(r['unidades_em_estoque'])} unidades, **{dinheiro_curto(r['valor_estoque_brl'])}** a custo",
            f"- {r['criticos']} críticos e {r['estoque_baixo']} com estoque baixo; {r['sem_estoque']} sem estoque",
            f"- **{r['itens_a_comprar']} itens a comprar** ({dinheiro_curto(r['custo_compras_brl'])})"
            + (f", prazo mais próximo {dia(r['proxima_data_limite'])}{' — já passou' if atrasado else ''}" if r["proxima_data_limite"] else ""),
            f"- {dinheiro_curto(r['valor_parado_brl'])} parados em {r['produtos_parados']} produtos sem saída há 60 dias",
            f"- {r['pedidos_em_andamento']} pedido(s) de compra em andamento"
            + (f" ({dinheiro_curto(r['valor_pedidos_em_andamento_brl'])})" if r["pedidos_em_andamento"] else ""),
        ]
        return {"texto": "\n".join(linhas),
                "sugestoes": ["O que comprar agora?", "Estoque parado", "O que mais saiu este mês?"],
                "acoes": [LINK_COMPRAS, LINK_RELATORIOS]}

    def _r_categoria(self, e):
        if not e["categoria"]:
            v = self.f.valor_estoque()
            linhas = [[c["categoria"], dinheiro_curto(c["valor_brl"]), f"{num(c['percentual'], 1)}%"] for c in v["categorias"]]
            return {"texto": "**Estoque por categoria**\n" + tabela(["Categoria", "Valor", "% do total"], linhas),
                    "sugestoes": ["Giro por categoria", "Estoque parado"]}
        cat = e["categoria"]
        produtos = [p for p in self.f.produtos if p["categoria"] == cat]
        repor = self.f.produtos_para_repor(categoria=cat)
        compra = self.f.previsao_compra(categoria=cat)
        parado = self.f.estoque_parado(categoria=cat)
        giro = next((g for g in self.f.giro_categorias()["categorias"] if g["categoria"] == cat), {})
        texto = (f"**{cat}**\n"
                 f"- {len(produtos)} produtos, {num(sum(p['estoque_atual'] for p in produtos))} unidades, "
                 f"{dinheiro_curto(sum(p['valor_estoque_brl'] for p in produtos))}\n"
                 f"- {repor['criticos']} críticos e {repor['estoque_baixo']} com estoque baixo\n"
                 f"- {compra['itens_a_comprar']} itens a comprar ({dinheiro_curto(compra['custo_total_brl'])})\n"
                 f"- {len(parado['itens'])} parados ({dinheiro_curto(parado['valor_filtrado_brl'])})")
        if giro.get("giro_anual") is not None:
            texto += f"\n- Giro de {num(giro['giro_anual'], 1)}× ao ano, cobertura de {giro['cobertura_dias']} dias"
        return {"texto": texto, "sugestoes": [f"O que comprar de {cat}?", f"Parados em {cat}", "O que mais saiu este mês?"],
                "acoes": [{"tipo": "link", "rotulo": "Ver produtos", "url": "products.html"}]}

    # ----- produtos -----

    def _lista_produtos(self, e, titulo=None):
        itens = [self.f.por_sku[s] for s in e["skus"]]
        total = sum(p["estoque_atual"] for p in itens)
        linhas = [[p["sku"], curto(p["produto"], 40), f"{num(p['estoque_atual'])} {p['unidade']}",
                   {"low": "Crítico", "warning": "Estoque baixo"}.get(p["status"], "Normal")] for p in itens]
        texto = (titulo or f"Encontrei **{len(itens)} produtos** parecidos — {num(total)} unidades no total:") + "\n" + \
            tabela(["SKU", "Produto", "Estoque", "Status"], linhas)
        return {"texto": texto,
                "sugestoes": [f"Detalhes do {p['sku']}" for p in itens[:3]] + ["Quando devo comprar eles?"]}

    def _r_produto(self, e):
        if not e["skus"]:
            if e["fornecedor"]:
                return self._r_fornecedor(e)
            if e["categoria"]:
                return self._r_categoria(e)
            return {"texto": "Qual produto? Pode dizer o nome (mesmo parte dele) ou o SKU.",
                    "sugestoes": ["Quanto tenho de notebook?", "Detalhes do SKU-1001"]}
        if not e["exato"] and len(e["skus"]) > 1:
            return self._lista_produtos(e)

        d = self.f.detalhes_produto(e["skus"][0])
        linhas = [
            f"**{d['produto']}** ({d['sku']})",
            f"- Estoque: **{num(d['estoque_atual'])} {d['unidade']}** — {d['status']} (mín. {d['estoque_minimo']}, máx. {d['estoque_maximo']})",
            f"- Local: {d['localizacao'] or '—'} · Categoria: {d['categoria']}",
            f"- Custo {dinheiro(d['custo_unitario_brl'])}" + (f", venda {dinheiro(d['preco_venda_brl'])}" if d.get("preco_venda_brl") else "")
            + f" · valor em estoque {dinheiro_curto(d['valor_estoque_brl'])}",
            f"- Fornecedor: {d['fornecedor']} ({d['prazo_entrega_dias']} dias de entrega)",
        ]
        if d["demanda_diaria"]:
            linhas.append(f"- Saída média de {num(d['demanda_diaria'], 2)}/dia · cobertura de "
                          f"{num(d['cobertura_dias'])} dias · ponto de pedido {d['ponto_pedido']}")
            if d["quantidade_sugerida"]:
                linhas.append(f"- **Comprar {d['quantidade_sugerida']} {d['unidade']} até {dia(d['comprar_ate'])}**")
        else:
            linhas.append(f"- Sem saídas nos últimos 90 dias (última: {dia(d['ultima_saida'], True) if d['ultima_saida'] else 'nunca'})")
        if d["classe_abc"]:
            linhas.append(f"- Curva ABC: classe **{d['classe_abc']}**")
        if d["em_pedido_aberto"]:
            ped = d["em_pedido_aberto"]
            linhas.append(f"- Já está no pedido {ped['id_pedido']} ({ped['status'].lower()}, {ped['quantidade']} {d['unidade']})")
        return {"texto": "\n".join(linhas),
                "sugestoes": ["Histórico dele", "Quando ele acaba?", "Fornecedor dele"],
                "acoes": [link_produto(d["sku"])]}

    def _r_historico(self, e):
        if not e["skus"]:
            ultimas = self.f.movimentacoes[:8]
            linhas = [[m["data_hora"][8:10] + "/" + m["data_hora"][5:7], curto(m.get("produto") or m["sku"], 30),
                       m["tipo_movimentacao"], m["quantidade"]] for m in ultimas]
            return {"texto": "**Últimas movimentações**\n" + tabela(["Data", "Produto", "Tipo", "Qtd."], linhas),
                    "acoes": [{"tipo": "link", "rotulo": "Abrir Movimentações", "url": "movements.html"}],
                    "sugestoes": ["O que mais saiu este mês?"]}
        if len(e["skus"]) > 1 and not e["exato"]:
            return self._lista_produtos(e, "Qual deles? Encontrei:")
        d = self.f.detalhes_produto(e["skus"][0])
        if not d["ultimas_movimentacoes"]:
            return {"texto": f"{d['produto']} não tem movimentações registradas."}
        linhas = [[dia(m["data"]), m["tipo"], m["quantidade"], m["documento"] or "—", m["responsavel"] or "—"]
                  for m in d["ultimas_movimentacoes"]]
        return {"texto": f"**Últimas movimentações de {d['produto']}**\n" + tabela(["Data", "Tipo", "Qtd.", "Documento", "Responsável"], linhas),
                "acoes": [link_produto(d["sku"], "Ver histórico completo")],
                "sugestoes": ["Quando ele acaba?", "Quando devo comprar ele?"]}

    def _r_ruptura(self, e):
        if e["skus"] and (e["exato"] or len(e["skus"]) == 1):
            d = self.f.detalhes_produto(e["skus"][0])
            if not d["demanda_diaria"]:
                return {"texto": f"{d['produto']} não teve saídas nos últimos 90 dias, então não há previsão de quando acaba."}
            if d["estoque_atual"] <= 0:
                return {"texto": f"{d['produto']} **já está sem estoque**. Comprar {d['quantidade_sugerida']} {d['unidade']} (prazo de {d['prazo_entrega_dias']} dias).",
                        "acoes": [link_produto(d["sku"])]}
            return {"texto": (f"No ritmo atual ({num(d['demanda_diaria'], 2)} {d['unidade']}/dia), **{d['produto']}** dura cerca de "
                              f"**{num(d['cobertura_dias'])} dias** — acaba por volta de {dia(d['ruptura_prevista'], True)}. "
                              + (f"Para não faltar, compre até {dia(d['comprar_ate'])}." if d["comprar_ate"] else "")),
                    "sugestoes": ["Quando devo comprar ele?", "Histórico dele"], "acoes": [link_produto(d["sku"])]}

        itens = self.f.previsao["itens"]
        if e["skus"]:
            itens = [i for i in itens if i["sku"] in e["skus"]]
        itens = [i for i in self.f._filtrar(itens, e["categoria"], e["fornecedor"]["id_fornecedor"] if e["fornecedor"] else None)
                 if i["ruptura_prevista"]]
        itens.sort(key=lambda i: i["ruptura_prevista"])
        if not itens:
            return {"texto": "Nenhum produto com previsão de acabar (sem saídas recentes)."}
        linhas = [[curto(i["produto"]), f"{i['estoque_atual']} {i['unidade']}",
                   "sem estoque" if i["estoque_atual"] <= 0 else dia(i["ruptura_prevista"])] for i in itens[:8]]
        return {"texto": "**O que acaba primeiro** (ritmo dos últimos 90 dias)\n" + tabela(["Produto", "Estoque", "Acaba em"], linhas),
                "sugestoes": ["Quando devo comprar?"], "acoes": [LINK_COMPRAS]}

    # ----- compras -----

    def _r_repor(self, e):
        if e["skus"] and e["exato"]:
            return self._r_quando_comprar(e)
        forn = e["fornecedor"]["id_fornecedor"] if e["fornecedor"] else None
        r = self.f.produtos_para_repor(e["categoria"], forn)
        filtro = e["categoria"] or (e["fornecedor"]["razao_social"] if e["fornecedor"] else None)
        if not r["itens"]:
            return {"texto": f"Nenhum produto{' de ' + filtro if filtro else ''} está no mínimo ou abaixo. 👍",
                    "sugestoes": ["Quando devo comprar?"]}
        linhas = [[curto(i["produto"]), f"{i['estoque_atual']}/{i['estoque_minimo']}", i["status"], i["sugestao_compra"]]
                  for i in r["itens"][:10]]
        texto = (f"**{r['criticos']} críticos e {r['estoque_baixo']} com estoque baixo**{' em ' + filtro if filtro else ''}\n"
                 + tabela(["Produto", "Estoque/mín.", "Status", "Comprar"], linhas))
        if len(r["itens"]) > 10:
            texto += f"\n…e mais {len(r['itens']) - 10}."
        texto += "\n\nA quantidade leva ao estoque máximo. Para saber **até quando** comprar, pergunte o ponto de pedido."
        return {"texto": texto, "sugestoes": ["Quando devo comprar?", "Gerar os pedidos sugeridos"],
                "acoes": [{"tipo": "link", "rotulo": "Ver produtos críticos", "url": "products.html?status=low"}]}

    def _r_quando_comprar(self, e):
        hoje = self.f.hoje.isoformat()
        if e["skus"] and (e["exato"] or len(e["skus"]) == 1):
            d = self.f.detalhes_produto(e["skus"][0])
            if not d["demanda_diaria"]:
                return {"texto": f"{d['produto']} não teve saídas nos últimos 90 dias — não precisa comprar agora."
                                 + (f" Ainda tem {d['estoque_atual']} {d['unidade']}." if d["estoque_atual"] else "")}
            texto = (f"**{d['produto']}**: saída de {num(d['demanda_diaria'], 2)} {d['unidade']}/dia, estoque {d['estoque_atual']}, "
                     f"ponto de pedido **{d['ponto_pedido']}** (inclui {d['estoque_seguranca']} de segurança). "
                     f"O fornecedor ({d['fornecedor']}) entrega em {d['prazo_entrega_dias']} dias.\n\n")
            if d["quantidade_sugerida"] and d["em_pedido_aberto"]:
                ped = d["em_pedido_aberto"]
                texto += (f"Precisa de {d['quantidade_sugerida']} {d['unidade']}, e isso **já está coberto** pelo pedido "
                          f"{ped['id_pedido']} ({ped['status'].lower()}, {ped['quantidade']} {d['unidade']}).")
                return {"texto": texto, "sugestoes": [f"Detalhes do {ped['id_pedido']}", "Histórico dele"],
                        "acoes": [link_produto(d["sku"]), LINK_COMPRAS]}
            if d["quantidade_sugerida"]:
                atraso = d["comprar_ate"] and d["comprar_ate"] < hoje
                texto += (f"**Comprar {d['quantidade_sugerida']} {d['unidade']} até {dia(d['comprar_ate'], True)}**"
                          + (" — o prazo já passou, compre hoje." if atraso else "."))
            else:
                texto += f"Ainda não precisa: compre até {dia(d['comprar_ate'], True)}." if d["comprar_ate"] else "Ainda não precisa comprar."
            if d["em_pedido_aberto"]:
                texto += f"\n\nObs.: já está no pedido {d['em_pedido_aberto']['id_pedido']} ({d['em_pedido_aberto']['status'].lower()})."
            return {"texto": texto, "sugestoes": ["Histórico dele", "Fornecedor dele"], "acoes": [link_produto(d["sku"]), LINK_COMPRAS]}

        forn = e["fornecedor"]
        r = self.f.previsao_compra(fornecedor=forn["id_fornecedor"] if forn else None, categoria=e["categoria"])
        if e["skus"]:
            r["itens"] = [i for i in r["itens"] if i["sku"] in e["skus"]]
        filtro = e["categoria"] or (forn["razao_social"] if forn else None)
        if not r["itens"]:
            return {"texto": f"Nada{' de ' + filtro if filtro else ''} atingiu o ponto de pedido. Nenhuma compra necessária agora.",
                    "sugestoes": ["Estoque parado", "Resumo do estoque"]}
        total = sum(i["custo_sugerido_brl"] for i in r["itens"])
        atrasados = sum(1 for i in r["itens"] if i["comprar_ate"] and i["comprar_ate"] < hoje)
        linhas = [[curto(i["produto"]), f"{i['quantidade_sugerida']} {i['unidade']}",
                   dia(i["comprar_ate"]) + (" ⚠" if i["comprar_ate"] and i["comprar_ate"] < hoje else ""),
                   curto(i["fornecedor"], 22)] for i in r["itens"][:10]]
        texto = (f"**{len(r['itens'])} {'item' if len(r['itens']) == 1 else 'itens'}{' de ' + filtro if filtro else ''} no ponto de pedido** — {dinheiro_curto(total)} no total"
                 + (f", {atrasados} com prazo vencido (⚠)" if atrasados else "") + ".\n"
                 + tabela(["Produto", "Comprar", "Até", "Fornecedor"], linhas))
        if len(r["itens"]) > 10:
            texto += f"\n…e mais {len(r['itens']) - 10}."

        acoes = [LINK_COMPRAS]
        sugestoes = []
        grupos = orders.sugestoes(self.conexao, hoje=self.f.hoje)
        if forn:
            grupo = next((g for g in grupos if g["id_fornecedor"] == forn["id_fornecedor"]), None)
            if grupo and self.admin:
                acoes.insert(0, self._acao_gerar(grupo))
        else:
            sugestoes = [f"O que comprar da {curto(g['fornecedor'].split(' ')[0], 20)}?" for g in grupos[:2]]
            if grupos and self.admin:
                sugestoes.append("Gerar os pedidos sugeridos")
        return {"texto": texto, "sugestoes": sugestoes or ["Pedidos em andamento"], "acoes": acoes}

    def _acao_gerar(self, grupo):
        return {"tipo": "gerar_pedido", "rotulo": f"Gerar pedido · {dinheiro_curto(grupo['total_brl'])}",
                "fornecedores": [grupo["id_fornecedor"]],
                "confirmar": f"Gerar pedido para {grupo['fornecedor']} com {len(grupo['itens'])} itens ({dinheiro(grupo['total_brl'])})?"}

    def _r_gerar_pedido(self, e):
        if not self.admin:
            return {"texto": "Só administradores geram pedidos de compra. Posso mostrar o que precisa ser comprado.",
                    "sugestoes": ["Quando devo comprar?"]}
        grupos = orders.sugestoes(self.conexao, hoje=self.f.hoje)
        if not grupos:
            return {"texto": "Não há sugestões pendentes: os itens no ponto de pedido já estão em pedidos abertos.",
                    "sugestoes": ["Pedidos em andamento"], "acoes": [LINK_COMPRAS]}
        if e["fornecedor"]:
            grupo = next((g for g in grupos if g["id_fornecedor"] == e["fornecedor"]["id_fornecedor"]), None)
            if not grupo:
                return {"texto": f"Não há itens da {e['fornecedor']['razao_social']} para pedir agora (ou já estão em pedido aberto).",
                        "acoes": [LINK_COMPRAS]}
            linhas = [[curto(i["produto"]), f"{i['quantidade_sugerida']} {i['unidade']}", dinheiro(i["custo_sugerido_brl"])] for i in grupo["itens"]]
            return {"texto": f"Pedido sugerido para **{grupo['fornecedor']}** — {dinheiro(grupo['total_brl'])}, entrega em {grupo['prazo_dias']} dias:\n"
                             + tabela(["Produto", "Qtd.", "Custo"], linhas) + "\n\nConfirme no botão para criar o pedido.",
                    "acoes": [self._acao_gerar(grupo), LINK_COMPRAS]}
        total = sum(g["total_brl"] for g in grupos)
        linhas = [[curto(g["fornecedor"], 30), len(g["itens"]), dinheiro_curto(g["total_brl"]), dia(g["comprar_ate"])] for g in grupos]
        return {"texto": f"Posso gerar **{len(grupos)} pedidos** (um por fornecedor), somando {dinheiro_curto(total)}:\n"
                         + tabela(["Fornecedor", "Itens", "Total", "Comprar até"], linhas)
                         + "\n\nConfirme no botão, ou peça só de um fornecedor (\"gere o pedido da Nexus\").",
                "acoes": [{"tipo": "gerar_pedido", "rotulo": f"Gerar {len(grupos)} pedidos", "fornecedores": None,
                           "confirmar": f"Gerar {len(grupos)} pedidos somando {dinheiro(total)}?"}, LINK_COMPRAS]}

    def _r_pedidos(self, e):
        if e["pedido"]:
            r = self.f.pedidos_compra(id_pedido=e["pedido"])
            if not r["pedidos"]:
                return {"texto": f"Não encontrei o pedido {e['pedido']}.", "sugestoes": ["Pedidos em andamento"]}
            p = r["pedidos"][0]
            linhas = [[curto(i["produto"]), f"{i['quantidade']} {i['unidade']}", dinheiro(i["total_brl"])] for i in p["itens"]]
            return {"texto": f"**{p['id_pedido']}** · {p['fornecedor']} · **{p['status']}** · {dinheiro(p['total_brl'])}\n"
                             f"Criado em {dia(p['criado_em'], True)} por {p['criado_por'] or '—'}"
                             + (f"; recebido em {dia(p['recebido_em'], True)} por {p['recebido_por']}" if p.get("recebido_em") else "")
                             + "\n" + tabela(["Produto", "Qtd.", "Total"], linhas),
                    "acoes": [{"tipo": "baixar", "rotulo": "Baixar PDF", "url": f"/api/pedidos/{p['id_pedido']}/pdf", "nome": f"{p['id_pedido']}.pdf"},
                              {"tipo": "baixar", "rotulo": "Baixar Excel", "url": f"/api/pedidos/{p['id_pedido']}/xlsx", "nome": f"{p['id_pedido']}.xlsx"},
                              LINK_COMPRAS]}

        status = None
        for nome in ("Aberto", "Enviado", "Recebido", "Cancelado"):
            if nlp.tem_alguma(e["texto"], [nlp.sem_acento(nome), nlp.sem_acento(nome) + "s"]):
                status = nome
        andamento = status is None and nlp.tem_alguma(e["texto"], ["andamento", "chegar", "pendente", "pendentes", "aguardando"])
        r = self.f.pedidos_compra(status=status, fornecedor=e["fornecedor"]["id_fornecedor"] if e["fornecedor"] else None)
        pedidos = [p for p in r["pedidos"] if not andamento or p["status"] in ("Aberto", "Enviado")]
        if not pedidos:
            texto = "Nenhum pedido " + (f"{status.lower()}" if status else "em andamento" if andamento else "de compra ainda") + "."
            if r["sugestoes_pendentes"]:
                texto += f" Há {r['sugestoes_pendentes']} fornecedor(es) com itens para pedir."
            return {"texto": texto, "sugestoes": ["Gerar os pedidos sugeridos" if self.admin else "Quando devo comprar?"],
                    "acoes": [LINK_COMPRAS]}
        contagem = {}
        for p in r["pedidos"]:
            contagem[p["status"]] = contagem.get(p["status"], 0) + 1
        linhas = [[p["id_pedido"], curto(p["fornecedor"], 28), p["status"], dinheiro_curto(p["total_brl"]), dia(p["criado_em"])] for p in pedidos[:10]]
        resumo = ", ".join(f"{n} {s.lower()}{'s' if n > 1 else ''}" for s, n in contagem.items())
        return {"texto": f"**{len(pedidos)} pedido(s)**{' em andamento' if andamento else ''} — no total: {resumo}.\n"
                         + tabela(["Pedido", "Fornecedor", "Status", "Total", "Criado"], linhas),
                "sugestoes": [f"Detalhes do {pedidos[0]['id_pedido']}"], "acoes": [LINK_COMPRAS],
                "contexto_extra": {"pedido": pedidos[0]["id_pedido"]}}

    def _r_fornecedor(self, e):
        if not e["fornecedor"]:
            lista = sorted(self.f.fornecedores, key=lambda f: f["razao_social"])
            linhas = [[f["id_fornecedor"], curto(f["razao_social"], 34), f"{f['lead_time_dias']} dias", f["total_produtos"]] for f in lista]
            return {"texto": f"**{len(lista)} fornecedores**\n" + tabela(["Código", "Fornecedor", "Entrega", "Produtos"], linhas),
                    "acoes": [{"tipo": "link", "rotulo": "Abrir Fornecedores", "url": "suppliers.html"}]}
        f = self.f.fornecedor_info(e["fornecedor"]["id_fornecedor"])
        texto = (f"**{f['razao_social']}** ({f['id_fornecedor']})\n"
                 f"- Contato: {f['contato_principal']} · {f['telefone']} · {f['email']}\n"
                 f"- {f['cidade_uf']} · CNPJ {f['cnpj']} · entrega em **{f['lead_time_dias']} dias**\n"
                 f"- {f['produtos']} produtos como fornecedor padrão ({dinheiro_curto(f['valor_estoque_brl'])} em estoque)\n"
                 f"- {f['itens_a_comprar']} {'item' if f['itens_a_comprar'] == 1 else 'itens'} a comprar agora ({dinheiro_curto(f['custo_compra_brl'])})")
        if f["pedidos_em_andamento"]:
            texto += "\n- Pedidos em andamento: " + ", ".join(f"{p['id_pedido']} ({p['status'].lower()})" for p in f["pedidos_em_andamento"])
        acoes = [{"tipo": "link", "rotulo": "Abrir Fornecedores", "url": "suppliers.html"}]
        grupo = next((g for g in orders.sugestoes(self.conexao, hoje=self.f.hoje) if g["id_fornecedor"] == f["id_fornecedor"]), None)
        if grupo and self.admin:
            acoes.insert(0, self._acao_gerar(grupo))
        return {"texto": texto, "acoes": acoes,
                "sugestoes": [f"O que comprar da {f['razao_social'].split(' ')[0]}?", "Pedidos em andamento"]}

    # ----- movimentações -----

    def _periodo_padrao(self, e):
        if e["periodo"]:
            return e["periodo"]
        fim = self.f.hoje
        return fim - timedelta(days=29), fim, "nos últimos 30 dias"

    def _r_movimentacoes(self, e):
        inicio, fim, desc = self._periodo_padrao(e)
        sku = e["skus"][0] if e["skus"] and (e["exato"] or len(e["skus"]) == 1) else None
        forn = e["fornecedor"]["id_fornecedor"] if e["fornecedor"] else None
        r = self.f.movimentacoes_periodo(inicio, fim, sku=sku, categoria=e["categoria"], fornecedor=forn)
        alvo = (self.f.por_sku[sku]["produto"] if sku else e["categoria"] or (e["fornecedor"]["razao_social"] if e["fornecedor"] else None))
        ant = r["periodo_anterior"]
        texto = f"**Movimentações {desc}**{' — ' + alvo if alvo else ''} ({dia(r['inicio'])} a {dia(r['fim'])})\n"
        if not r["movimentacoes"]:
            texto += "Nenhuma movimentação no período."
            if r["historico_ate"] and r["historico_ate"] < r["inicio"]:
                texto += f" O histórico registrado vai até {dia(r['historico_ate'], True)}."
            return {"texto": texto, "sugestoes": ["Movimentações do mês passado"]}
        texto += (f"- Entradas: **{num(r['entradas'])}** unidades ({dinheiro_curto(r['valor_entradas_brl'])}){variacao(r['entradas'], ant['entradas'])}\n"
                  f"- Saídas: **{num(r['saidas'])}** unidades ({dinheiro_curto(r['valor_saidas_brl'])}){variacao(r['saidas'], ant['saidas'])}\n"
                  f"- Saldo: {'+' if r['entradas'] >= r['saidas'] else ''}{num(r['entradas'] - r['saidas'])} · {r['movimentacoes']} lançamentos")
        if r["mais_saidas"] and not sku:
            texto += "\n\n**Mais saíram:** " + "; ".join(f"{curto(m['produto'], 30)} ({m['quantidade']})" for m in r["mais_saidas"][:3])
        return {"texto": texto, "sugestoes": ["Ranking de saídas", "Compare com o mês passado" if "mes" not in desc else "Saídas dos últimos 90 dias"],
                "acoes": [{"tipo": "link", "rotulo": "Abrir Movimentações", "url": "movements.html"}]}

    def _r_ranking(self, e):
        inicio, fim, desc = self._periodo_padrao(e)
        forn = e["fornecedor"]["id_fornecedor"] if e["fornecedor"] else None
        r = self.f.movimentacoes_periodo(inicio, fim, categoria=e["categoria"], fornecedor=forn, comparar=False)
        if not r["mais_saidas"]:
            texto = f"Nenhuma saída {desc}."
            if r["historico_ate"] and r["historico_ate"] < r["inicio"]:
                texto += f" O histórico vai até {dia(r['historico_ate'], True)}."
            return {"texto": texto, "sugestoes": ["O que mais saiu nos últimos 90 dias?"]}
        linhas = [[n + 1, curto(m["produto"], 38), num(m["quantidade"]), dinheiro_curto(m["valor_brl"])] for n, m in enumerate(r["mais_saidas"])]
        filtro = e["categoria"] or (e["fornecedor"]["razao_social"] if e["fornecedor"] else "")
        return {"texto": f"**O que mais saiu {desc}**{' — ' + filtro if filtro else ''}\n" + tabela(["#", "Produto", "Qtd.", "Valor"], linhas),
                "sugestoes": [f"Detalhes do {r['mais_saidas'][0]['sku']}", "Quando devo comprar ele?", "Curva ABC"],
                "contexto_extra": {"skus": [r["mais_saidas"][0]["sku"]], "exato": True}}

    def _r_anomalias(self, e):
        itens = self.f.anomalias()["itens"]
        if not itens:
            return {"texto": "Nenhuma saída fora do padrão nos últimos 30 dias. ✔", "sugestoes": ["O que mais saiu este mês?"]}
        linhas = [[dia(a["data_hora"]), curto(a["produto"]), a["quantidade"], f"{num(a['vezes_acima'], 1)}×"] for a in itens[:8]]
        return {"texto": "**Saídas fora do padrão** (últimos 30 dias)\n" + tabela(["Data", "Produto", "Qtd.", "vs. normal"], linhas)
                         + "\n\nVale conferir se foram lançamentos corretos.",
                "acoes": [{"tipo": "link", "rotulo": "Abrir Movimentações", "url": "movements.html"}]}

    # ----- relatórios -----

    def _r_abc(self, e):
        if e["skus"] and e["exato"]:
            d = self.f.detalhes_produto(e["skus"][0])
            item = next((i for i in self.f.abc["itens"] if i["sku"] == d["sku"]), None)
            if not item:
                return {"texto": f"{d['produto']} não teve consumo, então fica fora da curva ABC (classe C)."}
            return {"texto": f"**{d['produto']}** é classe **{item['classe']}**: {item['posicao']}º em valor consumido "
                             f"({dinheiro(item['valor_consumido_brl'])}, {num(item['percentual'], 2)}% do total).",
                    "acoes": [LINK_RELATORIOS]}
        classe = next((c for c in "ABC" if re.search(rf"\bclasse {c.lower()}\b", e["texto"])), None)
        r = self.f.curva_abc(classe)
        res = r["resumo"]
        resumo = "\n".join(f"- **{c}**: {res[c]['produtos']} produtos ({num(res[c]['percentual_produtos'], 0)}%) = {num(res[c]['percentual_valor'], 1)}% do consumo"
                           for c in "ABC")
        topo = [i for i in r["itens"] if i["classe"] == (classe or "A")][:8]
        linhas = [[i["posicao"], curto(i["produto"], 38), dinheiro_curto(i["valor_consumido_brl"]), f"{num(i['percentual_acumulado'], 1)}%"] for i in topo]
        return {"texto": f"**Curva ABC de consumo** ({dinheiro_curto(r['valor_total_brl'])} consumidos)\n{resumo}\n\n"
                         f"**Principais da classe {classe or 'A'}:**\n" + tabela(["#", "Produto", "Consumo", "Acum."], linhas),
                "sugestoes": ["O que é curva ABC?", "Estoque parado"], "acoes": [LINK_RELATORIOS]}

    def _r_parado(self, e):
        r = self.f.estoque_parado(e["categoria"])
        if not r["itens"]:
            return {"texto": f"Nenhum produto{' de ' + e['categoria'] if e['categoria'] else ''} parado há {r['janela_dias']} dias. ✔"}
        linhas = [[curto(i["produto"]), f"{i['estoque_atual']} {i['unidade']}", dinheiro_curto(i["valor_brl"]), i["dias_sem_saida"] or "nunca saiu"]
                  for i in r["itens"][:8]]
        texto = (f"**{len(r['itens'])} produtos parados**{' em ' + e['categoria'] if e['categoria'] else ''} — "
                 f"{dinheiro_curto(r['valor_filtrado_brl'])} sem saída há {r['janela_dias']}+ dias"
                 + ("" if e["categoria"] else f" ({num(r['percentual_do_estoque'], 1)}% do estoque)") + ".\n"
                 + tabela(["Produto", "Estoque", "Valor", "Dias"], linhas)
                 + "\n\nIdeias: promoção, devolução ao fornecedor, transferir ou rever o estoque mínimo.")
        return {"texto": texto, "sugestoes": ["Giro por categoria", "Curva ABC"],
                "acoes": [LINK_RELATORIOS, {"tipo": "baixar", "rotulo": "Baixar relatório Excel",
                                            "url": "/api/relatorios/exportar.xlsx", "nome": "relatorio-estoque.xlsx"}]}

    def _r_giro(self, e):
        g = self.f.giro_categorias()
        cats = g["categorias"]
        if e["categoria"]:
            cats = [c for c in cats if c["categoria"] == e["categoria"]]
        linhas = [[c["categoria"], "—" if c["giro_anual"] is None else f"{num(c['giro_anual'], 2)}×",
                   "—" if c["cobertura_dias"] is None else f"{c['cobertura_dias']} dias", dinheiro_curto(c["estoque_brl"])] for c in cats]
        texto = f"**Giro e cobertura** (saídas dos últimos {g['janela_dias']} dias)\n" + tabela(["Categoria", "Giro/ano", "Cobertura", "Em estoque"], linhas)
        validos = [c for c in cats if c["giro_anual"] is not None]
        if len(validos) > 1:
            lento = min(validos, key=lambda c: c["giro_anual"])
            texto += f"\n\n{lento['categoria']} gira mais devagar: o estoque dura {lento['cobertura_dias']} dias."
        return {"texto": texto, "sugestoes": ["O que é giro?", "Estoque parado"], "acoes": [LINK_RELATORIOS]}

    def _r_valor(self, e):
        v = self.f.valor_estoque(e["categoria"])
        if e["categoria"]:
            c = v["categorias"][0]
            texto = f"**{c['categoria']}** tem {dinheiro(c['valor_brl'])} em estoque ({num(c['percentual'], 1)}% do total de {dinheiro_curto(v['total_brl'])})."
        else:
            linhas = [[c["categoria"], dinheiro_curto(c["valor_brl"]), f"{num(c['percentual'], 1)}%"] for c in v["categorias"]]
            texto = f"**Valor do estoque: {dinheiro(v['total_brl'])}** (a custo)\n" + tabela(["Categoria", "Valor", "%"], linhas)
        texto += "\n\n**Mais valiosos:** " + "; ".join(f"{curto(p['produto'], 30)} ({dinheiro_curto(p['valor_brl'])})" for p in v["mais_valiosos"][:3])
        return {"texto": texto, "sugestoes": ["Estoque parado", "Curva ABC"], "acoes": [LINK_RELATORIOS]}


# ---------- Boas-vindas proativas ----------

SUGESTOES_POR_PAGINA = {
    "index": ["Resumo do estoque", "Quando devo comprar?", "O que mais saiu este mês?"],
    "products": ["O que preciso repor?", "Valor do estoque", "Estoque parado"],
    "movements": ["O que mais saiu no mês passado?", "Saídas fora do padrão", "Entradas dos últimos 15 dias"],
    "compras": ["Quando devo comprar?", "Pedidos em andamento", "Gerar os pedidos sugeridos"],
    "relatorios": ["Curva ABC", "Estoque parado", "Giro por categoria"],
    "suppliers": ["Quais fornecedores tenho?", "O que comprar de cada fornecedor?", "Pedidos em andamento"],
}


def boas_vindas(conexao, usuario=None, pagina=None, sku=None):
    ia = SmartAI(conexao, usuario)
    r = ia.f.resumo_geral()
    nome = (usuario or {}).get("nome", "").split(" ")[0]
    hora = datetime.now().hour
    cumprimento = "Bom dia" if hora < 12 else "Boa tarde" if hora < 18 else "Boa noite"

    avisos = []
    if r["sem_estoque"]:
        avisos.append(f"**{r['sem_estoque']} produtos sem estoque**")
    if r["comprar_agora"]:
        avisos.append(f"**{r['comprar_agora']} no ponto de pedido**")
    if r["proxima_data_limite"] and r["proxima_data_limite"] < r["data_referencia"]:
        avisos.append("compras com prazo vencido")
    texto = f"{cumprimento}{', ' + nome if nome else ''}! Sou o **Smart AI**."
    texto += (" Hoje temos " + ", ".join(avisos) + "." if avisos else " O estoque está em dia.")

    sugestoes = list(SUGESTOES_POR_PAGINA.get(pagina or "index", SUGESTOES_POR_PAGINA["index"]))
    contexto = {}
    if pagina == "product" and sku and sku in ia.f.por_sku:
        p = ia.f.por_sku[sku]
        texto += f" Quer saber algo sobre **{p['produto']}**?"
        sugestoes = ["Quando devo comprar ele?", "Quando ele acaba?", "Histórico dele"]
        contexto = {"skus": [sku], "exato": True, "intencao": "produto"}
    return {"texto": texto, "sugestoes": sugestoes, "acoes": [], "contexto": contexto}
