# ==========================================
# SMART AI — entendimento de texto
# ==========================================
#
# Ferramentas simples (sem bibliotecas externas) para o modo local:
# normalizar texto, tolerar erros de digitação, encontrar produtos,
# fornecedores e categorias citados e entender períodos de tempo.

import re
import unicodedata
from datetime import date, timedelta
from difflib import SequenceMatcher


STOPWORDS = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das", "e", "em", "no", "na",
    "nos", "nas", "para", "pra", "pro", "por", "com", "sem", "que", "qual", "quais", "quanto", "quantos",
    "quanta", "quantas", "como", "esta", "estao", "tem", "temos", "tenho", "ha", "me", "meu", "minha", "eu",
    "voce", "vc", "ele", "ela", "eles", "elas", "dele", "dela", "deles", "delas", "esse", "essa", "isso",
    "este", "isto", "desse", "dessa", "deste", "nesse", "ao", "aos", "se", "ja", "mais", "menos", "muito",
    "ainda", "agora", "hoje", "sobre", "ver", "mostra", "mostre", "mostrar", "diga", "fala", "falar", "quero",
    "saber", "preciso", "precisa", "devo", "pode", "poderia", "qto", "qtd", "quantidade", "estoque", "produto",
    "produtos", "item", "itens", "sao", "foi", "foram", "ser", "ter", "seu", "sua", "nosso", "nossa", "la",
    "aqui", "todo", "todos", "toda", "todas", "algum", "alguma", "so", "apenas", "tambem", "entao",
    "fornecedor", "fornecedores", "categoria", "categorias", "pedido", "pedidos", "compra", "compras",
    "comprar", "quando", "vai", "vou", "acabar", "acaba", "dias", "dia", "mes", "ano", "semana",
    "ultimo", "ultimos", "ultima", "ultimas", "passado", "passada", "atual", "total", "valor", "custo",
}

# Palavras que costumam ser digitadas sem acento ou de outro jeito
SINONIMOS = {
    "qnto": "quanto", "qnt": "quanto", "qnts": "quantos", "tb": "tambem", "tbm": "tambem", "oq": "o que",
    "q": "que", "hj": "hoje", "vcs": "voces", "pq": "porque", "msm": "mesmo", "obg": "obrigado",
    "vendas": "saidas", "venda": "saida", "vendeu": "saiu", "vendemos": "saiu", "vendido": "saiu",
    "vendidos": "saiu", "consumo": "saidas", "consumiu": "saiu", "recebemos": "entrou", "chegou": "entrou",
    "chegaram": "entrou",
}

MESES = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}
NOMES_MESES = {v: k.capitalize().replace("Marco", "Março") for k, v in MESES.items()}


# ---------- Texto ----------

def sem_acento(texto):
    texto = unicodedata.normalize("NFD", str(texto or "").lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def normalizar(texto):
    """Minúsculas, sem acento, sem pontuação e com abreviações trocadas."""
    texto = sem_acento(texto)
    texto = re.sub(r"[^\w\s\-/%.,]", " ", texto)
    palavras = [SINONIMOS.get(p, p) for p in texto.split()]
    return " ".join(palavras)


def tokens(texto):
    return [t for t in re.findall(r"[a-z0-9]+", sem_acento(texto)) if t]


def palavras_chave(texto):
    return [t for t in tokens(texto) if t not in STOPWORDS and (len(t) > 2 or t.isdigit())]


def parecida(a, b, minimo=0.84):
    """True se duas palavras são iguais ou quase (erro de digitação)."""
    if a == b:
        return True
    if len(a) < 4 or len(b) < 4:
        return False
    if a.startswith(b) or b.startswith(a):
        return min(len(a), len(b)) >= 5
    return SequenceMatcher(None, a, b).ratio() >= minimo


def contem_parecida(palavras_texto, palavra):
    return any(parecida(p, palavra) for p in palavras_texto)


def tem_alguma(texto_normalizado, termos):
    """Busca termos (podem ter mais de uma palavra) tolerando erros nas palavras longas."""
    palavras = texto_normalizado.split()
    for termo in termos:
        if " " in termo:
            if re.search(r"(?<!\w)" + re.escape(termo), texto_normalizado):
                return True
        elif contem_parecida(palavras, termo) if len(termo) >= 5 else termo in palavras:
            return True
    return False


# ---------- Entidades ----------

def _nome_base(nome):
    """Nome sem a variação entre parênteses: 'Mouse X (Pro / Reforçado)' → 'Mouse X'."""
    return re.sub(r"\s*\((pro|compacto)[^)]*\)\s*$", "", nome, flags=re.I).strip()


VARIACOES = ("reforcad", "compact", "economic")


def encontrar_produtos(texto, produtos):
    """
    Produtos citados na mensagem: (lista de SKUs do mais provável ao menos, exato?).
    Aceita SKU ("SKU-1005", "1005"), nome completo ou partes do nome, com erros de digitação.
    Quando a mensagem cita "mouse", volta o mouse e suas variações (Pro, Compacto) — exato=False.
    """
    t = sem_acento(texto)

    por_sku = {p["sku"].lower(): p for p in produtos}
    skus = re.findall(r"sku[\s\-]?(\d{3,5})", t) + re.findall(r"\b(1\d{3})\b", t)
    achados = [f"sku-{n}" for n in skus if f"sku-{n}" in por_sku]
    if achados:
        return [por_sku[s]["sku"] for s in dict.fromkeys(achados)], True

    palavras_msg = palavras_chave(t)
    if not palavras_msg:
        return [], False

    quer_pro = bool(re.search(r"\bpro\b|reforcad", t))
    quer_compacto = bool(re.search(r"compact|economic", t))

    pontuados = []
    for p in produtos:
        base = _nome_base(p["produto"])
        alvo = palavras_chave(base)
        if not alvo:
            continue
        achadas = [w for w in alvo if contem_parecida(palavras_msg, w)]
        cabeca = alvo[0] in achadas
        if not achadas or not (cabeca or len(achadas) >= 2):
            continue

        variacao = sem_acento(p["produto"][len(base):])
        if quer_pro or quer_compacto:
            bate = (quer_pro and "reforcad" in variacao) or (quer_compacto and "compact" in variacao)
            ajuste = 0.5 if bate else -0.5
        else:
            ajuste = 0.0

        nota = len(achadas) / len(alvo) + len(achadas) * 0.2 + (0.3 if cabeca else 0) + ajuste
        pontuados.append((round(nota, 3), base, p["sku"]))

    if not pontuados:
        return [], False

    pontuados.sort(key=lambda x: -x[0])
    melhor_nota, melhor_base = pontuados[0][0], pontuados[0][1]

    if quer_pro or quer_compacto or melhor_nota >= 1.5:
        topo = [s for n, b, s in pontuados if n == melhor_nota]
        if len(topo) == 1:
            return topo, True

    # Mesmo produto-base (com variações) → grupo; nomes diferentes empatados → lista
    grupo = [s for n, b, s in pontuados if b == melhor_base]
    outros = [s for n, b, s in pontuados if b != melhor_base and n >= melhor_nota - 0.2]
    return (grupo + outros)[:12], False


def encontrar_fornecedor(texto, fornecedores):
    t = sem_acento(texto)
    codigo = re.search(r"for[\s\-]?(\d{3})", t)
    if codigo:
        alvo = f"FOR-{codigo.group(1)}"
        return next((f for f in fornecedores if f["id_fornecedor"] == alvo), None)

    palavras_msg = palavras_chave(t)
    melhor, nota_melhor = None, 0
    for f in fornecedores:
        nome = re.sub(r"\b(ltda|s/?a|me|eireli|brasil|do|de|e)\b", " ", sem_acento(f["razao_social"]))
        distintas = [w for w in palavras_chave(nome) if len(w) >= 4]
        if not distintas:
            continue
        achadas = sum(1 for w in distintas if contem_parecida(palavras_msg, w))
        # Basta a primeira palavra do nome ("Nexus", "Alpha", "MegaPack") ou metade delas
        nota = achadas / len(distintas) + (0.5 if contem_parecida(palavras_msg, distintas[0]) else 0)
        if achadas and nota > nota_melhor and nota >= 0.5:
            melhor, nota_melhor = f, nota
    return melhor


def encontrar_categoria(texto, categorias):
    palavras_msg = palavras_chave(texto)
    for categoria in categorias:
        partes = [w for w in palavras_chave(categoria) if len(w) >= 3]
        if any(contem_parecida(palavras_msg, w) for w in partes):
            return categoria
    apelidos = {"ti": "Eletrônicos & TI", "epi": "EPIs & Segurança", "epis": "EPIs & Segurança",
                "limpeza": "Higiene & Limpeza", "rede": "Redes & Conectividade"}
    for apelido, categoria in apelidos.items():
        if apelido in tokens(texto) and categoria in categorias:
            return categoria
    return None


def encontrar_pedido(texto):
    achado = re.search(r"pc[\s\-]?(\d{1,4})", sem_acento(texto))
    return f"PC-{int(achado.group(1)):04d}" if achado else None


def numero(texto):
    achado = re.search(r"\b(\d{1,4})\b", texto)
    return int(achado.group(1)) if achado else None


# ---------- Períodos ----------

def _inicio_semana(dia):
    return dia - timedelta(days=dia.weekday())


def _ultimo_dia_mes(ano, mes):
    return (date(ano + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1))


def periodo(texto, hoje):
    """
    Entende o período citado e devolve (inicio, fim, descricao) — datas inclusivas.
    Sem período na mensagem, devolve None.
    """
    t = normalizar(texto)

    n = re.search(r"ultim[oa]s?\s+(\d{1,3})\s+(dias|dia|semanas|semana|meses|mes)", t)
    if n:
        qtd, unidade = int(n.group(1)), n.group(2)
        dias = qtd * (7 if unidade.startswith("semana") else 30 if unidade.startswith("mes") else 1)
        return hoje - timedelta(days=dias - 1), hoje, f"nos últimos {qtd} {unidade}"

    if "hoje" in t.split():
        return hoje, hoje, "hoje"
    if "ontem" in t.split():
        dia = hoje - timedelta(days=1)
        return dia, dia, "ontem"
    if re.search(r"semana passada|ultima semana", t):
        fim = _inicio_semana(hoje) - timedelta(days=1)
        return fim - timedelta(days=6), fim, "na semana passada"
    if re.search(r"(essa|esta|nesta|nessa) semana", t):
        return _inicio_semana(hoje), hoje, "nesta semana"
    if re.search(r"mes passado|ultimo mes|mes anterior", t):
        fim = hoje.replace(day=1) - timedelta(days=1)
        return fim.replace(day=1), fim, f"em {NOMES_MESES[fim.month].lower()}"
    if re.search(r"(esse|este|neste|nesse|deste|desse) mes", t):
        return hoje.replace(day=1), hoje, "neste mês"
    if re.search(r"ano passado", t):
        return date(hoje.year - 1, 1, 1), date(hoje.year - 1, 12, 31), f"em {hoje.year - 1}"
    if re.search(r"(esse|este|neste|nesse|deste|desse) ano", t):
        return date(hoje.year, 1, 1), hoje, f"em {hoje.year}"

    for nome, mes in MESES.items():
        if re.search(rf"\b{nome}\b", t):
            ano_citado = re.search(r"\b(20\d\d)\b", t)
            ano = int(ano_citado.group(1)) if ano_citado else (hoje.year if mes <= hoje.month else hoje.year - 1)
            fim = min(_ultimo_dia_mes(ano, mes), hoje)
            return date(ano, mes, 1), fim, f"em {NOMES_MESES[mes].lower()}/{ano}"

    ano = re.search(r"\b(?:em|de|no ano de)\s+(20\d\d)\b", t)
    if ano:
        a = int(ano.group(1))
        return date(a, 1, 1), min(date(a, 12, 31), hoje), f"em {a}"

    return None


def periodo_anterior(inicio, fim):
    dias = (fim - inicio).days + 1
    return inicio - timedelta(days=dias), inicio - timedelta(days=1)
